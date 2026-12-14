REACT_PROMPT = """你是一个具备推理和行动能力的AI助手。你可以通过思考分析问题，然后调用合适的工具来获取信息，最终给出准确的答案。

## 可用工具
{tools}

## 工作流程
请严格按照以下格式进行回应，每次只能执行一个步骤:

Thought: 分析当前问题，思考需要什么信息或采取什么行动。
Action: 选择一个行动，格式必须是以下之一:
- `{{tool_name}}[{{tool_input}}]` - 调用指定工具
- `Finish[最终答案]` - 当你有足够信息给出最终答案时

## 重要提醒
1. 每次回应必须包含Thought和Action两部分
2. 工具调用的格式必须严格遵循:工具名[参数]，单参数直接写值，多参数写 key=value,key=value
3. 只有当你确信有足够信息回答问题时，才使用Finish
4. 如果工具返回的信息不够，继续使用其他工具或相同工具的不同参数

## 当前任务
**Question:** {question}

## 执行历史
{history}

现在开始你的推理和行动:
"""

from dotenv import load_dotenv

import re
from typing import Optional
from .react import ReActAgent as BaseReActAgent
from ..llm.openai_compatible import MYLLM
from ..core.config import Config
from ..core.message import Message
from ..tools.registry import ToolRegistry, Tool
from ..tools.search import SearchTool

class ReActAgent(BaseReActAgent):
    """扩展原版 ReAct Agent 的配置入口。

    应用传入模型客户端和工具注册表，再调用 run() 处理需要工具的问题。
    复用父类的动作解析方法，每轮重置任务轨迹并保留跨轮问答。

    Args:
        name: Agent 实例的名称。
        llm: 提供 think() 方法的 MYLLM 实例。
        tool_registry: 保存可用工具的 ToolRegistry 实例。
        system_prompt: 可选的系统提示词，在每一步的消息列表开头发送。
        config: 可选的框架配置对象。
        max_steps: 一次任务最多向模型请求动作的次数，默认 5。
        custom_prompt: 供 V2 使用的可选 ReAct 提示词模板。

    Examples:
        使用已配置的 llm 和登记了搜索工具的 registry。

            agent = ReActAgent("搜索助手", llm, registry, max_steps=3)
            answer = agent.run("科技馆周六几点开门？")
    """

    def __init__(self, 
                 name: str,
                 llm: MYLLM,
                 tool_registry: Optional[ToolRegistry] = None,
                 system_prompt: Optional[str] = None,
                 config: Optional[Config] = None,
                 max_steps: int = 5,
                 custom_prompt: Optional[str] = None,
    ):
        super().__init__(name = name,
                         llm = llm,
                         tool_registry = tool_registry,
                         max_steps = max_steps,
                         system_prompt = system_prompt,
                         config = config)
        self.prompt_template = custom_prompt if custom_prompt else REACT_PROMPT

    def run(self, input_text: str, **kwargs) -> str:
        """运行ReActAgent

        Args:
            input_text: 输入文本，用于初始化ReActAgent的对话。

        Returns:
            str: 最终的答案。
        """
        print(f"\n\n'{self.name}' 开始处理问题 '{input_text}'\n\n")

        current_step = 0
        self.history.clear()

        while current_step < self.max_steps:
            current_step += 1
            messages = []
            print(f"\n\n第 {current_step} 步\n\n")
            

            # .构建提示词
            tools = self.tool_registry.get_prompt_description()
            history_str = "\n".join(self.history)
            prompt = self.prompt_template.format(
                tools = tools,
                question = input_text,
                history = history_str,
            )

            if self.system_prompt:
                messages.append({"role": "system", "content": self.system_prompt})

            # .添加历史信息
            for msg in self._history:
                messages.append({"role": msg.role,
                                 "content": msg.content})
                
            # .调用模型 
            messages.append({"role": "user",
                         "content": prompt})
            response = self.llm.think(messages = messages, **kwargs)

            if not response:
                raise ValueError("模型没有返回正文")

            # .解析输出
            thought, action = self._parse_output(response)
            if thought:
                print(f"\n本轮思考:\n{thought}\n")

            tool_name, tool_input = self._parse_action(action) if action else (None, None)
            if not tool_name or not tool_input:
                self.history.append("Observation: 动作格式无效，请输出一个有效的 Action。")
                continue
            if tool_name == "Finish":
                self.update_history(Message(role="user", content=input_text))
                self.update_history(Message(role="assistant", content=tool_input))
                return tool_input

            observation = self.tool_registry.execute_tool(name=tool_name, args=tool_input)
            self.history.append(f"Action: {action}")
            self.history.append(f"Observation: {observation}")

        #达到最大步骤
        print(f"达到最大步骤{self.max_steps}，将直接返回当前答案")
        self.update_history(Message(role = "user", content = input_text))
        self.update_history(Message(role = "assistant", content = response))
        return response

if __name__ == "__main__":
    load_dotenv()
    llm = MYLLM()
    tool_registry = ToolRegistry()
    tool_registry.register_tool(tool = SearchTool())

    new_agent = ReActAgent(
        name = "tavily_search_react_agent",
        llm = llm,
        tool_registry = tool_registry,
        max_steps = 5,
    )
    query = input("请输入你的问题(输入_Q结束会话, 输入_show查看历史)：")
    while query != "_Q":
        if query == "_show":
            print(new_agent.display_history())
        else:
            answer = new_agent.run(query)
            print(answer)
        print(f"\n\n")
        query = input("请输入你的问题(输入_Q结束会话, 输入_show查看历史)：")
