from typing import Optional, Iterator
import re

from ..core.agent import Agent
from ..core.config import Config
from ..core.message import Message
from ..tools.registry import ToolRegistry
from ..tools.tool_base import Tool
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

            agent = MysimpleAgent("助手", llm, system_prompt="请简洁回答。")
            reply = agent.run("你好")
    """

    def __init__(
            self,
            name: str,
            llm: MYLLM,
            system_prompt: Optional[str] = None,
            config: Optional[Config] = None,
            tool_registry: Optional[ToolRegistry] = None,
            enable_tool: bool = False,
    ):
        """初始化对话历史和工具调用设置。

        应用在创建对话 Agent 时传入模型和可选的工具注册表。

        Args:
            name: Agent 名称。
            llm: 接收消息并请求模型的客户端。
            system_prompt: 系统提示词。启用工具时作为工具提示词的基础。
            config: 可选的框架配置。
            tool_registry: 可选的工具注册表。
            enable_tool: 是否请求启用工具。未提供注册表或注册表为空时关闭。

        Examples:
            使用已配置的 llm 和包含计算器的注册表。

                registry = create_calculator_registry()
                agent = MysimpleAgent(
                    "计算助手", llm, "请回答数学问题。", tool_registry=registry
                )
                assert agent.enable_tool
        """
        super().__init__(name, llm, system_prompt, config)
        self.tool_registry = tool_registry
        self.enable_tool = enable_tool 
        if not self.tool_registry and self.enable_tool:
            print("警告：未传入工具注册表，工具调用已禁用。")
            self.enable_tool = False

        if self.tool_registry and not self.enable_tool:
            print("警告：传入工具注册表但未启用工具调用，将无法使用工具")

        print(f"初始化完成\n工具调用:{"启用" if self.enable_tool else "禁用"}")
        if self.enable_tool:
            print(f"工具和方法列表: \n{self.tool_registry.get_tools_description()}")

    def run(self, input_text: str, max_tool_iterations: int = 5, **kwargs) -> str:
        """使用历史和本次输入完成一轮对话。

        应用调用它取得整段回复。普通对话直接请求模型。工具分支在构造
        提示词后，由 _run_with_tools() 执行工具并向模型回传结果。
        一轮正常结束时把问答写入历史。

        Args:
            input_text: 当前用户问题或指令。
            max_tool_iterations: 最多处理多少轮工具请求，每轮可包含多个工具。
            **kwargs: 工具分支传给模型客户端的额外参数。普通对话分支不转发。

        Returns:
            模型生成的最终回复文本。

        Raises:
            UnboundLocalError: 启用工具并有可用工具时，当前提示词拼接有变量名拼写错误。

        Examples:
            在同一个关闭工具调用的 Agent 上调用两次，第二轮会带上第一轮的问答。

                agent = MysimpleAgent("助手", llm, "请简洁回答。", enable_tool=False)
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

        #如果不能使用工具，直接调用llm
        if not self.enable_tool:
            response = self.llm.think(message)
            self.update_history(Message(role = "user",
                                        content = input_text))
            self.update_history(Message(role = "assistant",
                                        content = response))
            print(f"{self.name}回答问题: {response}完毕")
            return response
        else:
            return self._run_with_tools(message, input_text, max_tool_iterations, **kwargs)
            
    def _get_enhanced_system_prompt(self) -> str:
        """组装系统提示词，按需补充可用工具和调用格式。

        run() 在发出请求前调用它，让模型知道有哪些工具以及如何请求调用。

        Returns:
            未启用工具或无工具说明时返回原系统提示词，该值可以是 None。
            启用工具时，预期在原提示词后附上工具清单和调用格式。

        Raises:
            UnboundLocalError: 有可用工具时，当前分支初始化的是 tool_section，
                后续却向未定义的 tools_section 追加文字。

        Examples:
            在关闭工具的 Agent 上读取系统提示词。

                agent = MysimpleAgent("助手", llm, "请简洁回答。", enable_tool=False)
                assert agent._get_enhanced_system_prompt() == "请简洁回答。"
        """
        base_prompt = self.system_prompt

        if not self.enable_tool:
            return base_prompt

        tool_descriptions = self.tool_registry.get_tools_description()

        if not tool_descriptions or tool_descriptions == "没有可用工具":
            return base_prompt

        tools_section = "\n\n## 可用工具\n"
        tools_section += "你可以使用以下工具来帮助回答问题:\n"
        tools_section += tool_descriptions + "\n"

        tools_section += "\n## 工具调用格式\n"
        tools_section += "当需要使用工具时，请使用以下格式:\n"
        tools_section += "`[TOOL_CALL:{tool_name}:{parameters}]`\n"
        tools_section += "例如:`[TOOL_CALL:search:Python编程]` 或 `[TOOL_CALL:memory:recall=用户信息]`\n\n"
        tools_section += "工具调用结果会自动插入到对话中，然后你可以基于结果继续回答。\n"        

        return base_prompt + tools_section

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

    def _parse_tool_params(self, tool_name: str, params: str) -> dict:
        """把模型给出的工具参数文本解析成字典。

        _execute_tool_call() 在执行 Tool 对象前调用它，为 Tool.run() 准备
        参数。多组键值对用逗号分开，每组只在第一个等号处拆分。若没有
        等号，按工具名把纯文本放进 query 或 input。memory 还会补上
        action="search"。

        Args:
            tool_name: 工具名称，例如 "search" 或 "memory"。
            params: 原始参数字符串，可以是纯文本或键值对。

        Returns:
            传给工具的参数字典。解析后的值保留为字符串。

        Raises:
            AttributeError: 当前多组键值对分支误调用了 key.stirp()。

        Examples:
            >>> agent._parse_tool_params("search", " query = x=1 ")
            {'query': 'x=1'}
            >>> agent._parse_tool_params("search", "Python 编程")
            {'query': 'Python 编程'}
            >>> agent._parse_tool_params("memory", "用户偏好")
            {'action': 'search', 'query': '用户偏好'}
            >>> agent._parse_tool_params("echo", "你好")
            {'input': '你好'}

        Note:
            多组参数 "action=search,query=Python,limit=3" 的预期字典为
            {"action": "search", "query": "Python", "limit": "3"}。
        """
        params_dict = {}
        if '=' in params:
            # 说明参数格式为 key=value 如 action=search, query=Python等
            if ',' in params:
                # 说明有多个参数，如 action=search, query=Python
                pairs = params.split(',')
                for pair in pairs:
                    if '=' in pair:
                        key, value = pair.split('=', 1)
                        params_dict[key.stirp()] = value.strip()

            else:
                # 说明只有一个参数，如 action=search
                key, value = params.split('=', 1)
                params_dict[key.strip()] = value.strip()

        else:
            # 说明直接传入参数, 格式为 action search, 逐个解析
            if tool_name == "search":
                params_dict = {'query': params}
            elif tool_name == "memory":
                params_dict = {'action': 'search',
                               'query': params}
            else:
                params_dict = {'input': params}

        return params_dict

    def _execute_tool_call(self, tool_name: str, params: str) -> str:
        """执行一次已解析的工具调用，并返回结果文本。

        _run_with_tools() 对每条解析出的调用执行此方法并收集结果。
        my_calculator 通过注册表接收原始表达式。其他工具先用
        _parse_tool_params() 生成字典，再交给相应 Tool 对象的 run()。

        Args:
            tool_name: 模型请求调用的工具名，用于在注册表中查找工具。
            params: _parse_tool_calls() 提取出的原始参数字符串。

        Returns:
            带工具名的结果文本。缺少注册表或处理过程抛出异常时返回错误提示。

        Examples:
            假设 agent 的工具注册表已注册 my_calculator。

            >>> print(agent._execute_tool_call("my_calculator", "2 + 3"))
            工具my_calculator执行结果:
            5
        """
        if not self.tool_registry:
            return "没有工具注册表"

        try:
            #智能参数解析
            if tool_name == "my_calculator":
                #计算器工具直接传入表达式
                result = self.tool_registry.execute_tool(name = tool_name, args = params)
            else:
                #其他工具智能解析参数
                param_dict = self._parse_tool_params(tool_name, params)
                tool = self.tool_registry.get_tool(tool_name)
                result = tool.run(param_dict)#注意这里的run方法可能还没写
        except Exception as e:
            return f"执行工具{tool_name}时出错: {str(e)}"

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
        self.update_history(Message(role = "user",
                                    content = input_text))
        self.update_history(Message(role = "assistant",
                                    content = final_response))

        print(f"{self.name}响应完成")
        return final_response

    def stream_run(self, input_text: str, **kwargs) -> Iterator[str]:
        """逐段产出一轮对话的模型回复。

        终端或界面消费这个生成器，收到片段后即可显示。方法使用当前历史
        组装请求，调用 MYLLM.think_stream_return() 取得文本。

        Args:
            input_text: 当前用户输入。
            **kwargs: 转发给模型客户端的额外参数。

        Yields:
            从模型客户端收到的文本片段。

        Examples:
            使用已配置的 agent 在同一行逐段显示回复。

                for text in agent.stream_run("你好"):
                    print(text, end="", flush=True)

        Note:
            当前循环中的 final_response == chunk 只比较字符串，因此迭代结束
            后保存的助手正文是空字符串。
        """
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

    def add_tool(self, tool: Tool) -> None:
        """把一个 Tool 对象加入当前 Agent 的注册表。

        应用可在创建 Agent 后调用它扩充注册表。是否进入工具调用循环
        仍由 enable_tool 的当前值决定。

        Args:
            tool: 已实现 run() 和 get_params() 的工具实例。

        Raises:
            AttributeError: 创建 Agent 时未提供工具注册表。

        Examples:
            假设 agent 已有注册表，echo_tool 是一个具体 Tool 实例。

                agent.add_tool(echo_tool)
                assert agent.tool_registry.get_tool(echo_tool.name) is echo_tool
        """
        if not self.enable_tool:
            raise AttributeError("Agent 未启用工具调用")
        if not self.tool_registry:
            raise AttributeError("Agent 未提供工具注册表")

        self.tool_registry.register_tool(tool = tool)
        print(f"工具 {tool.name} 已注册")

    def has_tools(self) -> bool:
        """查询当前 Agent 是否启用了工具调用并持有注册表。

        应用可以在展示或管理工具前调用此方法，确认工具调用状态。

        Returns:
            enable_tool 为 True 且存在注册表时返回 True，否则返回 False。
            工具数量可以通过注册表的 get_tool_counts() 查看。

        Examples:
            假设 agent 已启用工具调用，且注册表中有 my_calculator。

            >>> agent.has_tools()
            True
        """
        return self.enable_tool and self.tool_registry is not None

    def remove_tool(self, tool_name: str) -> None:
        """从当前 Agent 的注册表中移除一个工具。

        应用调用此方法撤下通过 add_tool() 注册的 Tool 对象。

        Args:
            tool_name: 要移除的工具名称。

        Raises:
            AttributeError: Agent 未启用工具调用，或未提供工具注册表。
            Exception: 对象注册表中找不到该工具名称。

        Examples:
            假设 agent 已启用工具并登记了计算器，echo_tool 是一个 Tool 实例。
            注册回显工具后将它移除，计算器仍可使用。

                agent.add_tool(echo_tool)
                count = agent.tool_registry.get_tool_counts()
                agent.remove_tool(echo_tool.name)
                assert agent.tool_registry.get_tool_counts() == count - 1
                assert agent.tool_registry.execute_tool("my_calculator", "2 + 3") == "5"
        """
        if not self.enable_tool:
            raise AttributeError("Agent 未启用工具调用")
        if not self.tool_registry:
            raise AttributeError("Agent 未提供工具注册表")

        self.tool_registry.unregister_tool(name = tool_name)

    def list_tools(self) -> list:
        """获取可用工具及用途说明。(仅tools不包括funcs)

        应用可调用此方法展示工具清单。方法直接采用注册表生成的文本格式。

        Returns:
            str: 每行一条的工具清单文本，实际返回值为字符串。

        Raises:
            AttributeError: Agent 未启用工具调用，或未提供工具注册表。

        Examples:
            假设 agent 已启用工具调用，并使用 create_calculator_registry()
            创建的计算器注册表。

            >>> print(agent.list_tools())
            - my_calculator: 简单的数学计算工具，支持基本运算(+,-,*,/)和sqrt函数
        """
        if not self.enable_tool:
            raise AttributeError("Agent 未启用工具调用")
        if not self.tool_registry:
            raise AttributeError("Agent 未提供工具注册表")

        tool_list = []
        for tool in self.tool_registry._tools.values():
            tool_list.append(f"- {tool.name}: {tool.description}")
        return tool_list
