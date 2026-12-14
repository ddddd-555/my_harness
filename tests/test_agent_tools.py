"""使用真实 Agent 和注册表，模拟模型与搜索服务，避免外部调用。"""

import unittest
from unittest.mock import Mock

from app.backend.session import ChatSession
from my_harness.agents.react_v2 import ReActAgent
from my_harness.agents.simple import MySimpleAgent
from my_harness.tools.calculator import create_calculator_registry
from my_harness.tools.registry import ToolRegistry
from my_harness.tools.search import SearchTool
from my_harness.tools.tool_base import ToolParam


class AgentToolsTest(unittest.TestCase):
    def test_both_agents_use_same_tools(self):
        for cls, replies in [
            (MySimpleAgent, ["[TOOL_CALL:my_calculator:17*23]",
                             "[TOOL_CALL:tavily_search:Python]", "完成"]),
            (ReActAgent, ["Action: my_calculator[17*23]",
                          "Action: tavily_search[Python]", "Action: Finish[完成]"]),
        ]:
            with self.subTest(agent=cls.__name__):
                registry = create_calculator_registry()
                search = SearchTool()
                search.search = Mock(return_value="离线检索结果")
                registry.register_tool(search)
                requests = []

                def think(messages):
                    requests.append(str(messages))
                    return replies[len(requests) - 1]

                agent = cls(name="测试", llm=Mock(think=think),
                            system_prompt="简洁回答", tool_registry=registry)
                self.assertEqual(list(ChatSession(agent).stream("计算并搜索")), ["完成"])
                self.assertIn("简洁回答", requests[0])
                self.assertIn("tavily_search", requests[0])
                self.assertIn("391", requests[1])
                self.assertIn("离线检索结果", requests[2])
                search.search.assert_called_once_with(query="Python")
                self.assertEqual([m.content for m in agent.get_history()], ["计算并搜索", "完成"])
                if cls is ReActAgent:
                    agent.llm.think = Mock(return_value="Action: Finish[下一轮]")
                    agent.run("继续")
                    self.assertEqual(agent.history, [])
                    self.assertNotIn("离线检索结果", str(agent.llm.think.call_args))

    def test_registration_switches_streaming_mode(self):
        llm = Mock()
        agent = MySimpleAgent("助手", llm)
        self.assertIsNot(agent.tool_registry, MySimpleAgent("另一个", llm).tool_registry)
        agent.tool_registry.register_func("echo", "回显", str.upper)
        llm.think.side_effect = ["[TOOL_CALL:echo:hi]", "已回显"]
        self.assertEqual(list(agent.run_stream_return("回显")), ["已回显"])
        self.assertIn("HI", str(llm.think.call_args))
        agent.tool_registry.unregister_func("echo")
        self.assertNotIn("echo", agent._get_enhanced_system_prompt())
        llm.think_stream_return.return_value = iter(["你", "好"])
        self.assertEqual(list(agent.run_stream_return("问候")), ["你", "好"])
        self.assertEqual(len(agent.get_history()), 4)

    def test_registry_errors_and_named_inputs(self):
        registry = create_calculator_registry()
        self.assertEqual(registry.execute_tool("my_calculator", "expression=2+3"), "5")
        self.assertIn("缺少参数", registry.execute_tool("my_calculator", {}))
        self.assertIn("参数错误", registry.execute_tool("my_calculator", {"expression": 1}))
        registry.unregister_tool("my_calculator")
        self.assertIn("不存在", registry.execute_tool("my_calculator", "1+2"))
        self.assertEqual(registry.list_tools(), [])
        self.assertIn("不存在", registry.execute_tool("my_calculator", "2+3"))

    def test_multiple_params(self):
        registry = ToolRegistry()
        tool = Mock()
        tool.name = "lookup"
        tool.get_params.return_value = [
            ToolParam(name="query", type="string", description="关键词"),
            ToolParam(name="limit", type="integer", description="数量", required=False, default=0),
        ]
        registry.register_tool(tool)
        registry.execute_tool("lookup", "query=a=b,limit=3")
        tool.run.assert_called_once_with({"query": "a=b", "limit": 3})
        registry.execute_tool("lookup", {"query": "Python"})
        tool.run.assert_called_with({"query": "Python", "limit": 0})
