from typing import Optional, Dict, Any, Literal
from datetime import datetime
from pydantic import BaseModel

#定义消息角色的类型，限制其取值
MessageRole = Literal["user", "assistant", "system", "tool"]

class Message(BaseModel):
    """保存一条对话消息。

    MysimpleAgent 在一轮对话结束后创建用户和助手消息，再交给
    Agent.update_history() 保存。

    Attributes:
        content: 消息正文。
        role: 消息角色，取值为 "user"、"assistant"、"system" 或 "tool"。
        timestamp: 消息创建时间，省略时使用当前本地时间。
        metadata: 会话编号等附加信息，键为字符串，省略时使用空字典。

    Examples:
        >>> msg = Message(
        ...     content="周六需要预约吗？",
        ...     role="user",
        ...     timestamp=datetime(2026, 12, 7, 9, 30),
        ...     metadata={"session_id": "chat-001", "turn": 1},
        ... )
        >>> msg.to_dict()
        {'role': 'user', 'content': '周六需要预约吗？'}
    """

    role: MessageRole
    content: str
    timestamp: datetime = None
    metadata: Optional[Dict[str, Any]] = None

    def __init__(self, content: str, role: MessageRole, **kwargs):
        """初始化并校验一条对话消息。

        MysimpleAgent 创建本轮历史消息时调用它，由 Pydantic 校验字段。

        Args:
            content: 消息正文。
            role: 用户、助手、系统指令或工具结果对应的角色名。
            **kwargs: 可选的 timestamp 和 metadata。

        Raises:
            pydantic.ValidationError: 正文、角色或附加字段不符合字段定义。

        Examples:
            >>> msg = Message("我叫小明", "user", metadata={"turn": 1})
            >>> msg.metadata
            {'turn': 1}
        """
        super().__init__(
            role = role,
            content = content,
            timestamp = kwargs.get("timestamp", datetime.now()),
            metadata = kwargs.get("metadata", {})
        )

    def to_dict(self) -> Dict[str, Any]:
        """提取模型对话请求使用的角色和正文。

        组装模型请求的应用可以调用这个方法，把框架内部的 Message
        转成接口所用的基础对话字典。

        Returns:
            仅含 role 和 content 的字典。时间戳和附加信息留在消息对象中。

        Examples:
            >>> Message("你好", "user", metadata={"turn": 1}).to_dict()
            {'role': 'user', 'content': '你好'}
        """

        return {
            "role": self.role,
            "content": self.content,
        }

    def __str__(self) -> str:
        """生成便于查看的单条消息文本。

        Python 在调用 str(msg) 或 print(msg) 时使用此方法。

        Returns:
            由中括号包裹的角色和正文组成的字符串。

        Examples:
            >>> print(Message("你好，小明！", "assistant"))
            [assistant]你好，小明！
        """
        return f"[{self.role}]{self.content}"
