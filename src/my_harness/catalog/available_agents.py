"""管理当前框架中可用的 Agent"""

from ..core.agent import Agent
from ..agents.simple import MySimpleAgent
from ..agents.react_v2 import ReActAgent

AVAILABLE_AGENTS: dict[str, type[Agent]] = {
    "simple": MySimpleAgent,
    "react": ReActAgent,
}