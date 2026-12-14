"""桌面聊天的离线回归测试。只替换模型的网络请求，保留实际的 Agent 和流式处理。"""

import json
import os
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient
from openai import APIStatusError

from app.backend.main import app
from app.backend.session import build_agent
from my_harness.llm.openai_compatible import MYLLM


def chunks(*texts):
    for text in texts:
        choice = SimpleNamespace(delta=SimpleNamespace(content=text))
        yield SimpleNamespace(choices=[choice])


class DesktopTest(unittest.TestCase):
    def setUp(self):
        llm = MYLLM(model="offline", apikey="test", baseurl="http://127.0.0.1:1")
        self.create = self.enterContext(patch.object(llm.client.chat.completions, "create"))
        agent = build_agent("simple", llm)
        self.enterContext(patch("app.backend.main.create_agent", return_value=agent))
        self.client = self.enterContext(TestClient(app))

    def send(self, message):
        reply = self.client.post("/api/chat", json={"message": message})
        self.assertTrue(reply.headers["content-type"].startswith("text/event-stream"))
        return [json.loads(line.removeprefix("data: ")) for line in reply.iter_lines() if line]

    def test_catalog_and_independent_agent_state(self):
        c = self.client
        self.assertTrue({"simple", "react"} <= {a["id"] for a in c.get("/api/agents").json()})
        url = "/api/tools/registered/my_calculator"
        self.assertEqual(c.put(url).json()["count"], 1)
        self.assertEqual(c.put(url).json()["count"], 1)
        self.assertIn("my_calculator", c.get("/api/tools/registered").json()["description"])
        self.create.side_effect = [chunks("[TOOL_CALL:my_calculator:17*23]"), chunks("完成")]
        calls = [{"name": "my_calculator", "input": "17*23", "output": "391"}]
        self.assertIn({"type": "tools", "text": calls}, self.send("算一下"))
        self.assertEqual(c.put("/api/agents/current/react").status_code, 200)
        self.assertEqual(c.get("/api/session").json()["history"], [])
        self.assertEqual(c.get("/api/tools/registered").json()["items"], [])
        c.put(url)
        self.create.side_effect = [chunks("Action: my_calculator[17*23]"), chunks("Action: Finish[完成]")]
        self.assertIn({"type": "tools", "text": calls}, self.send("再算一次"))
        self.assertEqual(c.delete(url).json()["count"], 0)
        c.delete("/api/session")
        c.put("/api/agents/current/simple")
        restored = c.get("/api/session").json()
        self.assertEqual(restored["tool_count"], 1)
        self.assertEqual(restored["history"][0]["content"], "算一下")
        self.assertEqual(restored["history"][1]["calls"], calls)
        c.delete("/api/session")
        self.assertEqual(c.get("/api/session").json()["tool_count"], 1)
        self.create.side_effect = [chunks("无需调用工具")]
        self.assertEqual([e["type"] for e in self.send("你好")], ["delta", "done"])

    def test_invalid_selection_and_busy_session(self):
        c = self.client
        self.assertEqual(c.put("/api/agents/current/unknown").status_code, 404)
        self.assertEqual(c.put("/api/tools/registered/unknown").status_code, 404)
        with patch.dict(os.environ, {"TAVILY_API_KEY": ""}):
            tools = c.get("/api/tools").json()["available"]
            search = next(t for t in tools if t["name"] == "tavily_search")
            self.assertIn("TAVILY_API_KEY", search["reason"])
            self.assertEqual(c.put("/api/tools/registered/tavily_search").status_code, 422)
        with patch.object(app.state.session, "busy", True):
            self.assertEqual(c.put("/api/agents/current/react").status_code, 409)
            self.assertEqual(c.put("/api/tools/registered/my_calculator").status_code, 409)
            self.assertEqual(c.delete("/api/tools/registered/my_calculator").status_code, 409)

    def test_stream_history_and_clear(self):
        self.create.return_value = chunks(None, "你好", "，**小林**")
        events = self.send("我叫小林")
        self.assertEqual([e["type"] for e in events], ["delta", "delta", "done"])
        self.assertIn("<strong>小林</strong>", events[-1]["text"])
        self.create.return_value = chunks("小林")
        self.send("我叫什么？")
        self.assertEqual(self.create.call_args.kwargs["messages"], [
            {"role": "user", "content": "我叫小林"},
            {"role": "assistant", "content": "你好，**小林**"},
            {"role": "user", "content": "我叫什么？"},
        ])
        self.assertEqual(len(self.client.get("/api/session").json()["history"]), 4)
        self.assertEqual(self.client.delete("/api/session").status_code, 204)
        self.assertEqual(self.client.get("/api/session").json()["history"], [])

    def test_failed_turn_does_not_change_previous_history(self):
        self.create.return_value = chunks("已经收到")
        self.send("你好")
        previous = self.client.get("/api/session").json()
        self.create.return_value = chunks("", " ")
        self.assertEqual(self.send("空响应")[-1]["type"], "error")
        self.create.side_effect = RuntimeError("private-info")
        error = self.send("异常")[0]
        self.assertEqual(error["type"], "error")
        self.assertNotIn("private-info", error["text"])
        self.assertEqual(self.client.get("/api/session").json(), previous)

    def test_billing_error_is_visible_without_private_details(self):
        request = httpx.Request("POST", "https://example.com/chat/completions")
        self.create.side_effect = APIStatusError(
            "Insufficient Balance: private-info",
            response=httpx.Response(402, request=request),
            body=None,
        )
        error = self.send("测试")[0]
        self.assertEqual(error["type"], "error")
        self.assertIn("HTTP 402", error["text"])
        self.assertIn("余额", error["text"])
        self.assertNotIn("private-info", error["text"])
        self.assertEqual(self.client.get("/api/session").json()["history"], [])

    def test_late_stream_cleanup_preserves_next_turn(self):
        # 客户端断开后，旧生成器可能到下一轮写完才被释放。
        self.create.return_value = chunks("尚未", "完成")
        previous_stream = app.state.session.stream("即将中断的问题")
        self.assertEqual(next(previous_stream), "尚未")
        self.create.return_value = chunks("新的答案")
        self.send("新的问题")
        previous_stream.close()
        history = self.client.get("/api/session").json()["history"]
        self.assertEqual([item["content"] for item in history], ["新的问题", "新的答案"])

    def test_unsuitable_requests_and_untrusted_markdown(self):
        self.assertEqual(self.client.post("/api/chat", json={"message": " "}).status_code, 422)
        denied = self.client.delete("/api/session", headers={"Origin": "https://example.com"})
        self.assertEqual(denied.status_code, 403)
        self.create.return_value = chunks("<script>alert(1)</script>\n![image](https://example.com)")
        html = self.send("测试")[-1]["text"]
        self.assertNotIn("<script>", html)
        self.assertNotIn("<img", html)
