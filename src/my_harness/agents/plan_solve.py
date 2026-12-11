from ..llm.openai_compatible import MYLLM

import ast
from dotenv import load_dotenv

PLANNER_PROMPT_TEMPLATE = """
你是一个顶级的AI规划专家。你的任务是将用户提出的复杂问题分解成一个由多个简单步骤组成的行动计划。
请确保计划中的每个步骤都是一个独立的、可执行的子任务，并且严格按照逻辑顺序排列。
你的输出必须是一个Python列表，其中每个元素都是一个描述子任务的字符串。

问题: {question}

请严格按照以下格式输出你的计划,```python与```作为前后缀是必要的:
```python
["步骤1", "步骤2", "步骤3", ...]
```
"""

EXECUTOR_PROMPT_TEMPLATE = """
你是一位顶级的AI执行专家。你的任务是严格按照给定的计划，一步步地解决问题。
你将收到原始问题、完整的计划、以及到目前为止已经完成的步骤和结果。
请你专注于解决“当前步骤”，并仅输出该步骤的最终答案，不要输出任何额外的解释或对话。

# 原始问题:
{question}

# 完整计划:
{plan}

# 历史步骤与结果:
{history}

# 当前步骤:
{current_step}

请仅输出针对“当前步骤”的回答:
"""

class Planner:
    """把较复杂的问题拆成一组有顺序的执行步骤。

    Plan_SolveAgent 先让 Planner 生成计划，再把计划传给 Executor。

    Attributes:
        llm_client: 用提示词生成计划文本的模型客户端。

    Examples:
        使用已配置的模型客户端生成计划。

            planner = Planner(llm)
            steps = planner.plan("先计算周二销量，再算两天总销量。")
    """

    def __init__(self, llm: MYLLM):
        """绑定生成计划使用的模型客户端。

        Plan_SolveAgent.__init__() 创建 Planner，让规划和执行共用同一个客户端。

        Args:
            llm: 提供 think() 的模型客户端。

        Examples:
            使用应用已创建的 llm 初始化规划器。

                planner = Planner(llm)
                assert planner.llm_client is llm
        """
        self.llm_client = llm

    def plan(self, question: str) -> list[str]:
        """请求模型拆解问题，再把回复解析为步骤列表。

        Plan_SolveAgent.run() 通过这个方法获得 Executor 的输入。模型按提示
        把 Python 列表放进带 python 标签的代码块，方法再用 ast.literal_eval()
        读出其中的列表字面量。

        Args:
            question: 需要分解的原始问题。

        Returns:
            计划列表，预期每一项都是一个步骤说明字符串。解析失败或结果
            为其他类型时返回空列表。

        Examples:
            假设模型按要求返回包含 "计算周二销量" 和 "计算总销量" 的列表。

                steps = planner.plan("周一卖了 15 个苹果，周二卖了两倍，两天共卖多少？")
                assert steps == ["计算周二销量", "计算总销量"]
        """
        prompt = PLANNER_PROMPT_TEMPLATE.format(
            question=question,
            )

        #为了生成计划构建一个简单的消息列表
        messages = [
            {"role": "user",
             "content": prompt},
        ]

        print(f"正在生成计划")
        response = self.llm_client.think(messages = messages)
        print(f"计划生成完成")

        #接下来解析LLM输出的列表
        try:
            # 找到```python和```之间的内容
            plan_str = response.split("```python")[1].split("```")[0].strip()

            # 使用ast.literal_eval来安全地执行字符串，将其转换为Python列表
            plan = ast.literal_eval(plan_str)

            return plan if isinstance(plan, list) else []
        except Exception as e:
            print(f"解析计划时发生错误: {e}")
            return []

class Executor:
    """按顺序执行计划中的步骤。

    Plan_SolveAgent 将 Planner 生成的列表交给它。执行时会把已有的
    步骤结果交给模型，供下一步参考。

    Attributes:
        llm_client: 提供各步骤答案的模型客户端。

    Examples:
        使用已配置的 llm 执行两个步骤。

            executor = Executor(llm)
            answer = executor.execute("两天共卖多少？", ["计算周二销量", "计算总销量"])
    """

    def __init__(self, llm: MYLLM):
        """绑定执行每个步骤时使用的模型客户端。

        Plan_SolveAgent.__init__() 在组装规划和执行阶段时创建 Executor。

        Args:
            llm: 提供 think() 的模型客户端。

        Examples:
            使用应用已创建的 llm 初始化执行器。

                executor = Executor(llm)
                assert executor.llm_client is llm
        """
        self.llm_client = llm

    def execute(self, question: str, plan: list[str]) -> str:
        """逐步执行计划，并返回最后一个步骤的结果。

        Plan_SolveAgent.run() 拿到有效计划后调用它。每步请求会带上原问题、
        完整计划、已完成的步骤和当前要执行的步骤。

        Args:
            question: 原始用户问题。
            plan: 非空的步骤列表，按所需执行顺序排列。

        Returns:
            最后一次模型回复。最后一个步骤没有文本回复时返回空字符串。

        Raises:
            UnboundLocalError: plan 为空时没有步骤结果可返回。

        Examples:
            假设两次模型回复依次为 "30" 和 "45"。

                answer = executor.execute("两天共卖多少？", ["计算周二销量", "计算总销量"])
                assert answer == "45"
        """

        history = "" #用于存储历史步骤和结果的字符串

        print(f"正在执行计划")

        for i, step in enumerate(plan):
            prompt = EXECUTOR_PROMPT_TEMPLATE.format(
                question = question,
                plan = plan,
                history = history if history else "无",
                current_step = step,
            )

            messages = [
                {"role": "user",
                 "content": prompt},
            ]

            response = self.llm_client.think(messages = messages) or ""

            #更新history
            history += f"步骤{i+1}: {step}\n结果: {response}\n\n"

            print(f"步骤{i+1}执行完成\n，结果: {response}")

        #循环结束后的最后一次响应就是最终答案
        final_answer = response
        return final_answer

class Plan_SolveAgent:
    """先拆解问题，再沿计划逐步求解。

    命令行示例和应用通过这个类串联 Planner 和 Executor。

    Attributes:
        llm_client: 两个阶段共享的模型客户端。
        planner: 负责生成步骤列表的规划器。
        executor: 负责执行步骤的执行器。

    Examples:
        使用已配置的 llm 创建 Agent 并让它打印处理结果。

            agent = Plan_SolveAgent(llm)
            agent.run("周一卖 15 个苹果，周二卖了两倍，两天共卖多少？")
    """

    def __init__(self ,llm: MYLLM):
        """创建共享同一个模型客户端的规划器和执行器。

        命令行入口和应用在开始处理问题前创建 Agent。

        Args:
            llm: 供规划和执行阶段使用的模型客户端。

        Examples:
            假设 llm 是调用方提供的客户端。

                agent = Plan_SolveAgent(llm)
                assert agent.planner.llm_client is agent.executor.llm_client
        """
        self.llm_client = llm
        self.planner = Planner(llm = self.llm_client)
        self.executor = Executor(llm = self.llm_client)

    def run(self, question):
        """为问题生成计划，再逐步执行并打印结果。

        模块的命令行入口用它运行水果销量示例。生成的计划为空时中止，
        否则把问题和计划交给 Executor.execute()。

        Args:
            question (str): 需要先规划再执行的问题。

        Returns:
            计划为空时返回空字符串。执行成功时打印最后一步的答案，
            当前方法会隐式返回 None。

        Examples:
            假设模型依次计算了周二销量和两天总销量。

                agent.run("周一卖 15 个苹果，周二卖了两倍，两天共卖多少？")
                # 终端最后一行：问题处理完成，最终答案: 45
        """
        print(f"开始处理问题:{question}")

        #调用planner生成计划
        plan = self.planner.plan(question = question)

        if not plan:
            print("任务中止，无法生成有效计划")
            return ""

        #调用executor执行计划
        final_answer = self.executor.execute(question=question, plan=plan)

        print(f"问题处理完成，最终答案: {final_answer}")

if __name__ == "__main__":
    load_dotenv()
    llm = MYLLM()
    agent = Plan_SolveAgent(llm = llm)
    agent.run("问题: 一个水果店周一卖出了15个苹果。周二卖出的苹果数量是周一的两倍。周三卖出的数量比周二少了5个。请问这三天总共卖出了多少个苹果？")
