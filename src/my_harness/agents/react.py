from ..llm.openai_compatible import MYLLM
#from ..tools.registry import Toolexecutor
from ..tools.registry import Tool, ToolRegistry
from ..tools.search import search, SearchTool
from ..core.agent import Agent
from ..core.config import Config

import re
from dotenv import load_dotenv
from typing import List, Dict, Optional

# ReAct 提示词模板
REACT_PROMPT_TEMPLATE = """
你是一个有能力调用外部工具的智能助手。

可用工具如下:
{tools}

请严格按照以下格式进行回应:

Thought: 你的思考过程，用于分析问题、拆解任务和规划下一步行动。
Action: 你决定采取的行动，必须是以下格式之一:
- `{{tool_name}}[{{tool_input}}]`:调用一个可用工具。
- `Finish[最终答案]`:当你认为已经获得最终答案时。
- 当你收集到足够的信息，能够回答用户的最终问题时，你必须在Action:字段后使用 Finish[最终答案] 来输出最终答案。
- 每轮只输出一个 `Action:`。工具参数必须写在一行，参数内不要使用方括号。最终答案可以多行。
- 发出动作后停止输出。工具结果由程序追加，不要模拟 `Observation` 或继续输出下一轮。

现在，请开始解决以下问题:
Question: {question}
History: {history}
"""

class ReActAgent(Agent):
    """交替请求模型和执行工具，直到模型给出最终答案。

    命令行示例或应用可用它回答需要搜索或其他外部信息的问题。

    Attributes:
        llm: 提供 think() 的模型客户端。
        tool_registry: 管理工具函数的 Toolregistry 实例。
        max_steps: 一次任务最多向模型请求多少次动作。
        history: 当前任务积累的动作和工具结果文本。

    Examples:
        将已配置的 llm 和已注册工具的 registry 传给 Agent。

            agent = ReActAgent("助手", llm, registry, max_steps=3)
            answer = agent.run("科技馆周六几点开门？")
    """

    def __init__(self,
                 name: str,
                 llm: MYLLM,
                 tool_registry: Optional[ToolRegistry] = None,
                 max_steps: int = 5,
                 system_prompt: Optional[str] = None,
                 config: Optional[Config] = None,):
        """保存模型客户端与工具执行器，并初始化任务历史。

        命令行入口在注册搜索工具后调用它，应用也可组装依赖后创建。

        Args:
            llm: 生成 Thought 和 Action 文本的模型客户端。
            tool_registry: 管理工具函数的 ToolRegistry 实例。
            max_steps: 每次 run() 可向模型请求动作的最大次数。

        Examples:
            使用已配置的 llm 和包含 Search 的执行器。

                registry = ToolRegistry()
                registry.register_tool(SearchTool())
                agent = ReActAgent("助手", llm, registry, max_steps=3)
                assert agent.tool_registry.get_tool("tavily_search").name == "tavily_search"
        """
        super().__init__(
            name = name, 
            llm = llm,
            system_prompt = system_prompt,
            config = config,
            tool_registry = tool_registry,)
        if max_steps < 1:
            raise ValueError("max_steps 必须大于 0")
        self.max_steps = max_steps
        self.history: list[str] = []

    def run(self, question: str):
        """清空上一次任务的轨迹，并运行 ReAct 循环。

        命令行入口在读到用户问题后调用它。方法把每次工具结果写入 history，
        再带给模型决定下一步。收到合法的 Finish 动作时结束。

        Args:
            question: 要处理的用户问题。

        Returns:
            Finish 方括号内的答案。模型未返回文本或步数用尽时返回 None。

        Examples:
            假设已注册 Search 工具，模型先返回 "Search[科技馆 周六开放时间]"，
            搜索完成后再返回 "Finish[周六上午九点开门]"。

                answer = agent.run("科技馆周六几点开门？")
                assert answer == "周六上午九点开门"
        """
        self.history = []    #清空历史记录
        current_step = 0
        retry_instruction = ""

        while current_step < self.max_steps:
            current_step += 1
            print(f"第{current_step}步")

            #1.格式化提示词 
            available_tools = self.tool_registry.get_prompt_description()
            history_str = "\n".join(self.history)
            prompt = REACT_PROMPT_TEMPLATE.format(
                tools = available_tools,
                question = question,
                history = history_str,
            )
            prompt += retry_instruction

            #2.调用llm生成回答
            messages = []
            if self.system_prompt:
                messages.append({"role": "system", "content": self.system_prompt})
            messages.append({"role": "user", "content": prompt})
            response = self.llm.think(messages=messages)

            if not response:
                print("LLM未能返回响应")
                return None

            #3.解析回答
            thought, action = self._parse_output(response)
            tool_name, tool_input = self._parse_action(action) if action else (None, None)
            if not tool_name or not tool_input:
                print("模型输出格式错误，本轮未执行动作")
                retry_instruction = (
                    "\n上一轮响应格式无效。请重新输出 Thought 和唯一一个 Action。"
                    "工具参数写在一行且不含方括号，动作后停止，不要生成 Observation。"
                )
                continue

            retry_instruction = ""
            if thought:
                print(f"思考: {thought}")

            #4.执行Action
            if tool_name == "Finish":
                return tool_input

            print(f"调用工具: {tool_name}, 输入: {tool_input}")

            observation = self.tool_registry.execute_tool(tool_name, tool_input)
            print(f"工具返回: {observation}")

            #5.记录历史,将本轮的 action 和 observation 记录到历史中
            self.history.append(f"Action: {action}")
            self.history.append(f"Observation: {observation}")

        #如果循环结束，说明没有找到最终答案
        print("已达到最大步数，未能找到最终答案")
        return None

    def _parse_output(self, text: str):
        """从模型回复中提取 Thought 文本和唯一的 Action。

        run() 在每步模型调用后使用它提取动作，供 _parse_action() 继续解析。

        Args:
            text: 模型返回的完整文本。

        Returns:
            (thought, action) 二元组。缺少 Thought 时该项为 None。
            Action 标记的数量不等于一时返回 (None, None)。

        Examples:
            >>> agent._parse_output("Thought: 先查开放时间。\\nAction: Search[科技馆]")
            ('先查开放时间。', 'Search[科技馆]')
            >>> agent._parse_output("Thought: 资料已齐。\\nAction: Finish[答案]")
            ('资料已齐。', 'Finish[答案]')
        """

        action_markers = list(re.finditer(r"^[ \t]*Action:[ \t]*", text, re.MULTILINE))
        if len(action_markers) != 1:
            return None, None

        action_marker = action_markers[0]
        thought_match = re.search(
            r"^[ \t]*Thought:[ \t]*(.*)",
            text[:action_marker.start()],
            re.MULTILINE | re.DOTALL,
        )
        thought = thought_match.group(1).strip() if thought_match else None
        action = text[action_marker.end():].strip()

        return thought, action

    def _parse_action(self, action_text: str):
        """把 Action 字符串拆成工具名和输入。

        run() 用名称查找工具函数。名称为 Finish 时，方括号里的文本
        就是最终答案。

        Args:
            action_text: _parse_output() 提取出的动作，例如 "Search[关键词]"。
                普通工具的输入须在同一行且不能含方括号。

        Returns:
            (工具名, 输入文本) 二元组。动作格式无效时返回 (None, None)。

        Examples:
            >>> agent._parse_action("Search[科技馆]")
            ('Search', '科技馆')
            >>> agent._parse_action("Finish[周六上午九点开门]")
            ('Finish', '周六上午九点开门')
        """

        if action_text.startswith("Finish["):
            match = re.fullmatch(r"(Finish)\[(.+)\]", action_text, re.DOTALL)
        else:
            match = re.fullmatch(r"(\w+)\[([^\[\]\r\n]+)\]", action_text)

        if match is None:
            return None, None

        return match.group(1), match.group(2).strip()


if __name__ == "__main__":
    load_dotenv()
    registry = ToolRegistry()
    tool = SearchTool()
    registry.register_tool(tool=tool)
    agent = ReActAgent(llm = MYLLM(), tool_registry=registry, name = "tavily_search_react_agent")
    query = input("请输入你的问题: ")
    answer = agent.run(query)
    print(f"答案: {answer}")
