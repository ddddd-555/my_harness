from ..llm.openai_compatible import MYLLM

from typing import List, Dict, Any, Optional, Literal
from dotenv import load_dotenv

INITIAL_PROMPT_TEMPLATE = """
你是一位资深的Python程序员。请根据以下要求，编写一个Python函数。
你的代码必须包含完整的函数签名、文档字符串，并遵循PEP 8编码规范。

要求: {task}

请直接输出代码，不要包含任何额外的解释。
"""

REFLECT_PROMPT_TEMPLATE = """
你是一位极其严格的代码评审专家和资深算法工程师，对代码的性能有极致的要求。
你的任务是审查以下Python代码，并专注于找出其在<strong>算法效率</strong>上的主要瓶颈。

# 原始任务:
{task}

# 待审查的代码:
```python
{code}
```

请分析该代码的时间复杂度，并思考是否存在一种<strong>算法上更优</strong>的解决方案来显著提升性能。
如果存在，请清晰地指出当前算法的不足，并提出具体的、可行的改进算法建议（例如，使用筛法替代试除法）。
如果代码在算法层面已经达到最优，才能回答“无需改进”。

请直接输出你的反馈，不要包含任何额外的解释。
"""

REFINE_PROMPT_TEMPLATE = """
你是一位资深的Python程序员。你正在根据一位代码评审专家的反馈来优化你的代码。

# 原始任务:
{task}

# 你上一轮尝试的代码:
{last_code_attempt}
评审员的反馈：
{feedback}

请根据评审员的反馈，生成一个优化后的新版本代码。
你的代码必须包含完整的函数签名、文档字符串，并遵循PEP 8编码规范。
请直接输出优化后的代码，不要包含任何额外的解释。
"""

class Memory:
    """按顺序保存代码版本和评审意见。

    ReflectionAgent 用它找回最近生成的代码，供下一次评审或最终返回使用。

    Attributes:
        records: 记录列表，每项包含 type 和 content。

    Examples:
        保存一版代码并取出。

            memory = Memory()
            memory.add_record("execution", "def answer(): return 42")
            assert memory.get_last_execution() == "def answer(): return 42"
    """

    def __init__(self):
        """创建用于保存本实例反思记录的空列表。

        ReflectionAgent.__init__() 为每个 Agent 实例创建一份 Memory。

        Examples:
            >>> memory = Memory()
            >>> memory.add_record("execution", "def answer(): return 42")
            记忆已更新，记录类型为execution
            >>> memory.get_last_execution()
            'def answer(): return 42'
        """
        self.records: List[Dict[str, Any]] = []

    def add_record(self, record_type: Literal["execution", "reflection"], content: str):
        """追加一条代码版本或评审记录。

        ReflectionAgent.run() 在首次生成代码、收到评审反馈和改写代码后
        调用它，供后续阶段取回记录。

        Args:
            record_type: "execution" 表示代码版本，"reflection" 表示评审意见。
            content: 要保存的代码或反馈文本。

        Examples:
            给已有的 memory 添加一条评审意见。

                memory.add_record("reflection", "可以避免重复计算。")
                assert memory.records[-1]["content"] == "可以避免重复计算。"
        """
        record = {"type": record_type,
                  "content": content}
        self.records.append(record)

        print(f"记忆已更新，记录类型为{record_type}")

    def get_trajectory(self) -> str:
        """把已有记录拼成可阅读的轨迹文本。

        调试代码可用它查看各轮尝试与反馈，也可以把结果放进自定义提示词。

        Returns:
            按记录顺序输出、由换行分隔的文本。没有记录时返回空字符串。

        Examples:
            假设 memory 先记录了一版代码 "def answer(): return 42"，
            随后记录了评审意见 "无需改进"。

                trajectory = memory.get_trajectory()
                assert trajectory.splitlines() == [
                    "上一轮尝试(代码): def answer(): return 42",
                    "上一轮反馈: 无需改进",
                ]
        """
        trajectory_parts = []
        for record in self.records:
            if record['type'] == "execution":               
                trajectory_parts.append(f"上一轮尝试(代码): {record['content']}")
            else:
                trajectory_parts.append(f"上一轮反馈: {record['content']}")

        return "\n".join(trajectory_parts)

    def get_last_execution(self) -> Optional[str]:
        """取回最后保存的一版代码。

        ReflectionAgent.run() 在构造评审提示词和返回最终代码时调用它，
        从历史末尾查找最近的一条 execution 记录。

        Returns:
            最近一条 execution 记录的内容。没有这类记录时返回 None。

        Examples:
            在两版代码和一条反馈中取出最近的代码。

            >>> memory = Memory()
            >>> memory.add_record("execution", "def answer(): return 40")
            记忆已更新，记录类型为execution
            >>> memory.add_record("reflection", "函数应返回 42。")
            记忆已更新，记录类型为reflection
            >>> memory.add_record("execution", "def answer(): return 42")
            记忆已更新，记录类型为execution
            >>> memory.get_last_execution()
            'def answer(): return 42'
        """
        for record in reversed(self.records):
            if record['type'] == "execution":
                return record['content']
        return None

class ReflectionAgent:
    """通过模型评审和改写迭代改进 Python 代码。

    命令行示例或应用将编程要求交给它，以获得最新生成的代码版本。

    Attributes:
        llm_client: 生成代码和评审意见的模型客户端。
        memory: 保存代码和反馈的短期记录。
        max_iterations: 最多执行的评审轮数。

    Examples:
        使用已配置的 llm 发起代码生成任务。

            agent = ReflectionAgent(llm, max_iterations=2)
            code = agent.run("写一个计算斐波那契数列第 n 项的函数。")
    """

    def __init__(self, llm: MYLLM, max_iterations: int = 5):
        """设置模型客户端和反思轮数，并创建记忆实例。

        命令行入口和应用调用它，为一个新 Agent 准备代码生成和评审所需的状态。

        Args:
            llm: 提供 think() 的模型客户端。
            max_iterations: 初稿生成后允许执行的最大评审轮数。

        Examples:
            使用已配置的 llm，最多进行两轮评审。

                agent = ReflectionAgent(llm, max_iterations=2)
                code = agent.run("写一个返回 42 的 Python 函数。")
        """
        self.llm_client = llm
        self.memory = Memory()
        self.max_iterations = max_iterations

    def run(self, task: str):
        """生成代码初稿，按评审意见循环改写。

        命令行入口和应用用它执行一项编程任务。评审返回包含 "无需改进"
        的文字，或达到评审轮数上限时结束。

        Args:
            task: 要生成的 Python 函数及其约束。

        Returns:
            Memory 中最新的代码文本。模型调用失败且最新记录为空时可能返回 None。

        Raises:
            TypeError: 模型评审请求返回 None，无法检查结束标记。

        Examples:
            若模型生成 "def answer(): return 42"，随后评价 "无需改进"。

                code = agent.run("编写一个返回 42 的函数。")
                assert code == "def answer(): return 42"
        """
        print(f"开始执行任务:{task}")

        # 第一次执行
        print(f"第一次尝试...")
        initial_prompt = INITIAL_PROMPT_TEMPLATE.format(task = task)
        initial_code = self._get_llm_response(initial_prompt)
        self.memory.add_record(record_type = "execution", content = initial_code)

        # 反思与优化
        for i in range(self.max_iterations):
            print(f"第{i+1}轮反思与优化...")

            #反思
            print("开始反思...")
            last_code = self.memory.get_last_execution()
            reflect_prompt = REFLECT_PROMPT_TEMPLATE.format(
                task = task,
                code = last_code,
            )
            feedback = self._get_llm_response(reflect_prompt)
            self.memory.add_record(record_type = "reflection", content = feedback)

            #检查是否结束
            if "无需改进" in feedback:
                print("无需改进，任务完成")
                break

            #优化
            print("开始优化...")
            refine_prompt = REFINE_PROMPT_TEMPLATE.format(
                task = task,
                last_code_attempt = last_code,
                feedback = feedback,
            )
            refined_code = self._get_llm_response(refine_prompt)
            self.memory.add_record(record_type = "execution", content = refined_code)

        final_code = self.memory.get_last_execution()
        print(f"任务完成, 最终代码:\n {final_code}")
        return final_code

    def _get_llm_response(self, prompt: str) -> str:
        """将一条阶段提示词交给模型并取得回复。

        run() 在生成初稿、审查代码和根据反馈改写时用它，三个阶段共用
        同一模型客户端。

        Args:
            prompt: 已填入任务、代码或反馈的完整提示词。

        Returns:
            模型返回的完整文本。MYLLM.think() 调用失败时返回 None。

        Examples:
            使用已配置的 agent 发出一条初稿生成指令。

                code = agent._get_llm_response("请写一个返回 42 的 Python 函数。")
        """
        messages = [{"role": "user",
                     "content": prompt}]
        response = self.llm_client.think(messages)
        return response

if __name__ == "__main__":
    load_dotenv()
    agent = ReflectionAgent(llm = MYLLM())
    agent.run(task = "编写一个函数，计算斐波那契数列的第n项")
