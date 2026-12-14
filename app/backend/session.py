"""应用与手写 Agent 的连接点。"""

import json
import os
from collections.abc import Generator
from contextlib import closing
from pathlib import Path

from dotenv import load_dotenv

from my_harness.catalog.available_agents import AVAILABLE_AGENTS
from my_harness.catalog.available_tools import AVAILABLE_TOOLS
from my_harness.core.agent import Agent
from my_harness.llm.openai_compatible import MYLLM
from my_harness.tools.registry import ToolRegistry


class DesktopRegistry(ToolRegistry):
    """记录本轮实际经过注册表的调用，工具分派仍由框架完成。"""

    def __init__(self):
        super().__init__()
        self.calls = []

    def execute_tool(self, name, args):
        result = super().execute_tool(name, args)
        raw = args if isinstance(args, str) else json.dumps(args, ensure_ascii=False)
        output = str(result)
        if output.startswith("搜索时发生错误"):
            output = "搜索失败，请检查 Tavily 配置和网络。"
        self.calls.append({"name": name, "input": raw, "output": output})
        return result


def build_agent(agent_id: str, llm: MYLLM) -> Agent:
    cls = AVAILABLE_AGENTS[agent_id]
    return cls(name=cls.__name__, llm=llm, tool_registry=DesktopRegistry())


def create_agent() -> Agent:
    """启动时只实例化默认 Agent，其他实例按需创建。"""
    load_dotenv(Path(__file__).resolve().parents[2] / ".env")
    return build_agent("simple", MYLLM())


def tool_status(name: str) -> str:
    if name == "tavily_search" and not os.getenv("TAVILY_API_KEY", "").strip():
        return "缺少 TAVILY_API_KEY，配置后请重启"
    return ""


class ChatSession:
    """同一窗口复用模型客户端，每个 Agent 保留独立历史、工具和调用记录。"""

    def __init__(self, agent: Agent):
        self.agent_id = next(key for key, cls in AVAILABLE_AGENTS.items() if type(agent) is cls)
        self.agents = {self.agent_id: agent}
        self.traces = {self.agent_id: {}}
        self.busy = False

    @property
    def agent(self):
        return self.agents[self.agent_id]

    @property
    def trace(self):
        return self.traces[self.agent_id]

    def select(self, agent_id: str):
        if agent_id not in self.agents:
            self.agents[agent_id] = build_agent(agent_id, self.agent.llm)
            self.traces[agent_id] = {}
        self.agent_id = agent_id

    def clear(self):
        self.agent.clear_history()
        self.trace.clear()
        registry = self.agent.tool_registry
        if isinstance(registry, DesktopRegistry):
            registry.calls.clear()

    def tools(self):
        registry = self.agent.tool_registry
        registered = {item["name"] for item in registry.list_tools()}
        available = []
        for name, cls in AVAILABLE_TOOLS.items():
            reason = tool_status(name)
            try:
                tool = cls()
                description = tool.description
                if tool.name != name:
                    reason = "目录名称与工具注册名不一致"
            except Exception:
                description = cls.__name__
                reason = "无法初始化，请检查工具依赖"
            available.append({"name": name, "description": description,
                              "registered": name in registered, "reason": reason})
        return {"available": available, "description": registry.get_tools_description(),
                "count": len(registered)}

    def stream(self, message: str) -> Generator[str, None, None]:
        """逐段转发答案。Agent 在正常迭代结束后把完整问答写入历史。"""
        agent = self.agent
        registry = agent.tool_registry
        previous = agent.get_history()
        trace = self.trace
        if isinstance(registry, DesktopRegistry):
            registry.calls = []
        try:
            has_text = False
            with closing(agent.run_stream_return(message)) as chunks:
                for chunk in chunks:
                    if chunk:
                        has_text = has_text or bool(chunk.strip())
                        yield chunk
            if not has_text:
                raise ValueError("模型没有返回正文")
            if isinstance(registry, DesktopRegistry) and registry.calls:
                trace[len(agent.get_history()) - 1] = registry.calls
        except Exception:
            # 只处理本轮执行错误和空回复。停止时抛出的 GeneratorExit 会直接
            # 关闭流，不能在旧生成器回收时回滚已完成的后续对话。
            if agent.get_history() != previous:
                agent.clear_history()
                for item in previous:
                    agent.update_history(item)
            raise
