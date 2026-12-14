"""定义 Agent 的运行接口和对话历史操作。"""
from abc import ABC, abstractmethod
from typing import Optional, Iterator
from .message import Message
from .config import Config
from ..llm.openai_compatible import MYLLM
from ..tools.registry import ToolRegistry

class Agent(ABC):
    """为具体 Agent 提供统一的运行接口和对话历史。

    MySimpleAgent 继承这个类，复用模型客户端、配置和历史管理。

    Attributes:
        name: Agent 名称，用于日志和调试。
        llm: 已创建的模型客户端。
        system_prompt: 角色设定或系统指令。
        config: 当前 Agent 使用的框架配置。

    Examples:
        使用已配置的 llm 完成一轮对话，再查看历史中的助手回复。

            agent = MySimpleAgent("助手", llm, system_prompt="请简洁回答。")
            reply = agent.run("你好")
            assert agent.get_history()[-1].content == reply
    """

    def __init__(
            self,
            name: str,
            llm: MYLLM,
            system_prompt: Optional[str] = None,
            config: Optional[Config] = None,
            tool_registry: Optional[ToolRegistry] = None,
        ):
        """保存通用依赖，为当前实例创建独立的历史列表。

        MySimpleAgent.__init__() 调用此方法完成基类初始化。

        Args:
            name: Agent 名称。
            llm: 调用方传入的模型客户端。
            system_prompt: 可选的系统提示词。
            config: 可选的配置对象，省略时创建 Config()。
            tool_registry: 省略时为当前实例新建空注册表。

        Examples:
            创建子类实例时传入的设置由基类保存。

                agent = MySimpleAgent("助手", llm, system_prompt="请用中文回答。")
                assert agent.system_prompt == "请用中文回答。"
        """
        self.name = name
        self.llm = llm
        self.system_prompt = system_prompt
        self.config = config or Config()
        self.tool_registry = tool_registry if tool_registry is not None else ToolRegistry()
        self._history : list[Message] = []

    @abstractmethod
    def run(self, input_text: str, **kwargs) -> str:
        """约定处理一条用户输入的抽象接口。

        应用调用具体 Agent 的 run() 来处理请求。子类实现消息组装、
        模型调用和结果处理，例如 MySimpleAgent.run()。

        Args:
            input_text: 当前用户输入。
            **kwargs: 由具体子类解释的运行参数。

        Returns:
            子类生成的最终回复文本。

        Examples:
            对已创建的具体 Agent 实例发起一轮对话。

                reply = agent.run("请用一句话介绍自己。")
        """
        pass

    def run_stream_return(self, input_text: str, **kwargs) -> Iterator[str]:
        """为没有逐段输出能力的 Agent 提供统一的生成器入口。

        Yields:
            run() 返回的完整答案，只产出一次。子类可以覆盖此方法。

        Examples:
            >>> answer = "".join(agent.run_stream_return("你好"))
        """
        yield self.run(input_text, **kwargs)

    def update_history(self, message: Message):
        """将一条消息追加到当前实例的对话历史。

        MySimpleAgent 的普通对话、工具循环和流式对话用它保存本轮
        用户消息及助手回复，供后续轮次读取。

        Args:
            message: 要追加的 Message 对象。

        Examples:
            向已有的 Agent 实例添加一条用户消息。

                message = Message("我叫小明", "user")
                agent.update_history(message)
                assert agent.get_history()[-1].content == "我叫小明"
        """
        self._history.append(message)

    def clear_history(self):
        """清空当前 Agent 实例的对话历史。

        应用可在复用 Agent 开启新对话时调用，避免把前一段对话带入模型请求。

        Examples:
            在复用 Agent 开始新对话前，移除上一段对话中的消息。

                agent.update_history(Message("记住我叫小明", "user"))
                agent.clear_history()
                assert agent.get_history() == []
        """
        self._history.clear()

    def get_history(self) -> list[Message]:
        """读取当前 Agent 的历史列表。

        应用和测试可以调用它查看已经保存的消息。

        Returns:
            按顺序保存的 Message 列表的浅拷贝。修改返回列表的结构仅影响
            副本，列表中的 Message 对象仍与原历史共享。

        Examples:
            取出包含本轮回答的历史列表。

                agent.update_history(Message("你好，小明！", "assistant"))
                history = agent.get_history()
                assert history[-1].content == "你好，小明！"
        """
        return self._history.copy()

    def display_history(self) -> None:
        """按消息顺序在终端显示当前 Agent 的对话历史。

        命令行入口或应用可在一轮对话结束后调用此方法。它通过
        get_history() 读取已保存的消息，打印每条消息的角色和原始正文，
        保留正文里的换行和公式。

        Examples:
            对已保存一轮问答的计算助手调用此方法。

                agent.display_history()
                # 对话历史（计算助手）
                # user：
                # 2 + 3 等于多少？
                #
                # assistant：
                # 2 + 3 = 5。
        """
        history = self.get_history()
        print(f"对话历史（{self.name}）")
        if not history:
            print("暂无对话记录。")
            return

        entries = [
            f"{message.role}：\n{message.content}"
            for message in history
        ]
        print("\n\n".join(entries))
        print("\n" * 5)

    def __str__(self) -> str:
        """生成包含 Agent 名称和模型标识的调试文本。

        Python 在调用 str(agent) 或 print(agent) 时使用此方法。

        Returns:
            形如 "Agent(name=助手, provider=demo-model)" 的字符串。
            当前 provider 标签下显示的是 self.llm.model。

        Examples:
            若 agent 的名称为 "助手"，模型标识为 "demo-model"。

                assert str(agent) == "Agent(name=助手, provider=demo-model)"
        """
        return f"Agent(name={self.name}, provider={self.llm.model})"
