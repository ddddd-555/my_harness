from typing import Optional, Iterator, Any
import re

from ..core.agent import Agent
from ..core.config import Config
from ..core.message import Message
from ..tools.registry import ToolRegistry
from ..llm.openai_compatible import MYLLM

class MySimpleAgent(Agent):
    """处理多轮对话，并按配置执行文本标记形式的工具调用。

    应用创建此类来使用普通对话、工具对话或流式展示。同一实例复用
    Agent 基类保存的历史。

    Attributes:
        tool_registry: 用于查询和执行工具的注册表。
        enable_tool: run() 是否进入工具调用循环。

    Examples:
        使用已配置的 llm 发起一轮对话。

            agent = MySimpleAgent("助手", llm, system_prompt="请简洁回答。")
            reply = agent.run("你好")
    """

    def __init__(
            self,
            name: str,
            llm: MYLLM,
            system_prompt: Optional[str] = None,
            config: Optional[Config] = None,
            tool_registry: Optional[ToolRegistry] = None,
            enable_tool: bool = True,
    ):
        """初始化对话历史和工具调用设置。

        应用在创建对话 Agent 时传入模型和可选的工具注册表。

        Args:
            name: Agent 名称。
            llm: 接收消息并请求模型的客户端。
            system_prompt: 系统提示词。启用工具时作为工具提示词的基础。
            config: 可选的框架配置。
            tool_registry: 可选的工具注册表。
            enable_tool: 是否允许调用工具。注册表为空时使用普通对话。

        Examples:
            使用已配置的 llm 和包含计算器的注册表。

                registry = create_calculator_registry()
                agent = MySimpleAgent(
                    "计算助手", llm, "请回答数学问题。", tool_registry=registry
                )
                assert agent.enable_tool
        """
        super().__init__(name, llm, system_prompt, config, tool_registry)
        self.enable_tool = enable_tool

    def has_tools(self) -> bool:
        """每轮重新判断，使注册和注销即时生效，并尊重显式禁用设置。"""
        return self.enable_tool and self.tool_registry.get_tool_counts() > 0

    def run(self, input_text: str, max_tool_iterations: int = 5, **kwargs) -> str:
        """使用历史和本次输入完成一轮对话。

        应用调用它取得整段回复。普通对话直接请求模型。工具分支在构造
        提示词后，由 _run_with_tools() 执行工具并向模型回传结果。
        一轮正常结束时把问答写入历史。

        Args:
            input_text: 当前用户问题或指令。
            max_tool_iterations: 最多处理多少轮工具请求，每轮可包含多个工具。
            **kwargs: 转发给模型客户端。

        Returns:
            模型生成的最终回复文本。

        Examples:
            在同一个关闭工具调用的 Agent 上调用两次，第二轮会带上第一轮的问答。

                agent = MySimpleAgent("助手", llm, "请简洁回答。", enable_tool=False)
                agent.run("我叫小明。")
                reply = agent.run("我叫什么？")
        """
        print(f"'{self.name}' 正在处理问题: \n{input_text}")

        #构建消息列表
        message = []

        #添加系统消息，包含工具信息
        enhanced_system_prompt = self._get_enhanced_system_prompt()
        message.append({"role": "system",
                        "content": enhanced_system_prompt})

        #添加历史消息
        for msg in self._history:
            message.append({"role": msg.role,
                            "content": msg.content})

        #添加当前用户信息
        message.append({"role": "user",
                        "content": input_text})

        if self.has_tools():
            return self._run_with_tools(message, input_text, max_tool_iterations, **kwargs)

        response = self.llm.think(message, **kwargs)
        if not response:
            raise ValueError("模型没有返回正文")
        self.update_history(Message(role="user", content=input_text))
        self.update_history(Message(role="assistant", content=response))
        return response

    def _get_enhanced_system_prompt(self) -> str:
        """为 run() 生成包含当前工具名称、参数和调用格式的系统提示词。"""
        base = self.system_prompt or "你是一个有用的 AI 助手。"
        if not self.has_tools():
            return base
        return (
            f"{base}\n\n## 可用工具\n{self.tool_registry.get_prompt_description()}\n"
            "需要工具时输出 [TOOL_CALL:工具名:参数]，工具名必须使用清单里的原名。"
            "单参数直接写值，多参数写 key=value,key=value。"
            "等待工具结果后再回答。"
        )

    def _parse_tool_calls(self, text) -> list:
        """从模型回复中提取工具调用标记。

        _run_with_tools() 收到回复后用它判断本轮是否需要执行工具。
        调用方用工具名和参数执行工具，再用完整标记清理回复文本。

        Args:
            text (str): 模型返回的文本，可以包含正文和工具调用标记。

        Returns:
            按出现顺序排列的调用记录列表。每条记录包含工具名 tool_name、
            原始参数 params 和完整标记 original。没有匹配时返回空列表。

        Examples:
            >>> text = "先算一下。[TOOL_CALL:my_calculator:2 + 3]"
            >>> calls = agent._parse_tool_calls(text)
            >>> calls[0]["tool_name"], calls[0]["params"]
            ('my_calculator', '2 + 3')
            >>> text.replace(calls[0]["original"], "")
            '先算一下。'
        """
        pattern = r'\[TOOL_CALL:([^:]+):([^\]]+)\]'
        matches = re.findall(pattern, text)

        tool_calls = []
        for tool_name, params in matches:
            tool_calls.append({"tool_name": tool_name,
                               "params": params,
                               "original": f"[TOOL_CALL:{tool_name}:{params}]"})
        return tool_calls

    def _execute_tool_call(self, tool_name: str, params: str) -> str:
        """将模型标记中的原始输入交给注册表，供工具循环回传结果。

        Examples:
            >>> agent._execute_tool_call("my_calculator", "17*23")
            '工具my_calculator执行结果:\\n391'
        """
        result = self.tool_registry.execute_tool(name=tool_name, args=params)
        return f"工具{tool_name}执行结果:\n{result}"

    def _run_with_tools(self, message: list, input_text: str, max_tool_iterations: int = 5, **kwargs) -> str:
        """循环处理模型的工具请求，并保存最终问答。

        run() 在启用工具时调用它。方法把清理后的回复和工具结果追加到
        message，供下一次模型请求使用。达到轮次上限后再请求一次模型，
        直接使用那次回复。

        Args:
            message: 本轮的消息列表，工具循环会就地追加中间消息。
            input_text: 原始用户问题，结束时用于保存历史。
            max_tool_iterations: 处理工具请求的最大轮数。
            **kwargs: 转发给 MYLLM.think() 的请求参数。

        Returns:
            没有工具调用的回复，或达到上限后最后一次模型请求的回复。

        Examples:
            假设已注册计算器，模型先返回 "[TOOL_CALL:my_calculator:2 + 3]"，
            收到工具结果后再返回 "答案是 5"。

                messages = [{"role": "user", "content": "2 + 3 等于多少？"}]
                reply = agent._run_with_tools(messages, "2 + 3 等于多少？")
                assert reply == "答案是 5"
        """
        current_iteration = 0
        final_response = ""
        while current_iteration < max_tool_iterations:

            #调用LLM, 先返回要用什么工具
            response = self.llm.think(message, **kwargs)

            if not response:
                raise ValueError("模型没有返回正文")

            #解析返回的工具调用
            tool_calls = self._parse_tool_calls(response)

            if tool_calls:   #llm决定需要调用工具
                print(f"检测到{len(tool_calls)}个工具调用")
                
                #执行所有工具并收集结果
                tool_results =[]
                clean_response = response

                for tool in tool_calls:
                    result = self._execute_tool_call(tool_name = tool["tool_name"],
                                                     params = tool["params"])
                    tool_results.append(result)
                    clean_response = clean_response.replace(tool["original"], "")

                #构建包含工具结果的消息
                message.append({"role": "assistant",
                                "content": clean_response})

                #将工具结果添加到消息中
                tool_results_text = "\n\n".join(tool_results)
                message.append({"role": "user",
                                "content": f"工具执行结果:\n{tool_results_text}\n\n基于结果给出回答"})

                current_iteration += 1
                continue

            #如果不需要使用工具，则提前直接返回LLM的回答
            final_response = response
            break

        #如果超过最大迭代次数，直接获取最后一次的回答
        if current_iteration >= max_tool_iterations:
            final_response = self.llm.think(messages=message, **kwargs)

        #保存对话历史
        if not final_response:
            raise ValueError("模型没有返回正文")
        self.update_history(Message(role="user", content=input_text))
        self.update_history(Message(role="assistant", content=final_response))
        return final_response

    def run_stream_return(self, input_text: str, **kwargs) -> Iterator[str]:
        """供终端和桌面应用迭代本轮回复。

        Yields:
            普通对话逐段返回。存在可用工具时，复用 run() 的工具循环，
            只返回一次最终答案，避免暴露半截工具指令或重复保存历史。

        Examples:
            >>> answer = "".join(agent.run_stream_return("计算 17*23"))
        """
        if self.has_tools():
            yield from super().run_stream_return(input_text, **kwargs)
            return

        print(f"'{self.name}' 开始流式处理问题:\n{input_text}")

        message = []

        if self.system_prompt:
            message.append({"role": "system",
                            "content": self.system_prompt})

        for msg in self._history:
            message.append({"role": msg.role,
                            "content": msg.content})

        message.append({"role": "user",
                        "content": input_text})

        #流式调用llm
        final_response = ""
        print("流式输出:", end = "")

        for chunk in self.llm.think_stream_return(messages=message, **kwargs):
            final_response += chunk
            print(chunk, end = "")
            yield chunk

        print() #换行 

        #保存对话历史
        self.update_history(Message(role = "user",
                                    content = input_text))
        self.update_history(Message(role = "assistant",
                                    content = final_response))

        print(f"{self.name}流式响应完成")
