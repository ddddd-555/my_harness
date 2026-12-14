"""本地 Agent 选择、工具管理和 SSE 聊天接口。"""

import json
from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import StreamingResponse
from markdown_it import MarkdownIt
from openai import APIConnectionError, APIStatusError, APITimeoutError, AuthenticationError, RateLimitError
from pydantic import BaseModel, StringConstraints
from starlette.concurrency import iterate_in_threadpool

from .session import AVAILABLE_AGENTS, AVAILABLE_TOOLS, ChatSession, tool_status

router = APIRouter(prefix="/api")
# 模型回复不允许嵌入原始 HTML 或自动加载外部图片。
markdown = MarkdownIt("commonmark", {"html": False, "breaks": True}).enable("table").disable("image")


class ChatRequest(BaseModel):
    message: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


def session_from(request: Request) -> ChatSession:
    return request.app.state.session


async def exclusive_session(request: Request) -> AsyncIterator[ChatSession]:
    """在事件循环内预约本轮，响应结束或客户端断开时释放。"""
    session = session_from(request)
    if session.busy:
        raise HTTPException(409, "正在生成回复，请稍后再试。")
    session.busy = True
    try:
        yield session
    finally:
        session.busy = False


@router.get("/session")
async def read_session(request: Request):
    """刷新页面时恢复当前窗口的模型信息和已完成的对话。"""
    session = session_from(request)
    agent = session.agent
    history = []
    for index, msg in enumerate(agent.get_history()):
        if msg.role in {"user", "assistant"}:
            item = msg.to_dict()
            if msg.role == "assistant":
                item["html"] = markdown.render(msg.content)
                item["calls"] = session.trace.get(index, [])
            history.append(item)
    return {"agent": agent.name, "agent_id": session.agent_id, "model": agent.llm.model,
            "tool_count": agent.tool_registry.get_tool_counts(),
            "busy": session.busy, "history": history}


@router.get("/agents")
async def agents():
    return [{"id": key, "name": cls.__name__} for key, cls in AVAILABLE_AGENTS.items()]


@router.put("/agents/current/{agent_id}")
async def select_agent(agent_id: str, session: ChatSession = Depends(exclusive_session)):
    if agent_id not in AVAILABLE_AGENTS:
        raise HTTPException(404, "未在 catalog 登记此 Agent。")
    try:
        session.select(agent_id)
    except Exception:
        raise HTTPException(422, "Agent 初始化失败，请检查构造参数。") from None
    return {"agent_id": session.agent_id}


@router.get("/tools")
async def tools(request: Request):
    return session_from(request).tools()


@router.get("/tools/registered")
async def registered(request: Request):
    registry = session_from(request).agent.tool_registry
    return {"items": registry.list_tools(), "description": registry.get_tools_description()}


@router.put("/tools/registered/{name}")
@router.delete("/tools/registered/{name}")
async def set_tool(name: str, request: Request, session: ChatSession = Depends(exclusive_session)):
    if name not in AVAILABLE_TOOLS:
        raise HTTPException(404, "未在 catalog 登记此工具。")
    registry = session.agent.tool_registry
    exists = any(item["name"] == name for item in registry.list_tools())
    if request.method == "PUT" and not exists:
        if reason := tool_status(name):
            raise HTTPException(422, reason)
        try:
            tool = AVAILABLE_TOOLS[name]()
        except Exception:
            raise HTTPException(422, "无法初始化该工具，请检查依赖。") from None
        if tool.name != name:
            raise HTTPException(422, "目录名称与工具注册名不一致。")
        registry.register_tool(tool)
    elif request.method == "DELETE" and exists:
        registry.unregister_tool(name)
    return session.tools()


@router.delete("/session", status_code=204)
async def clear_session(session: ChatSession = Depends(exclusive_session)):
    session.clear()
    return Response(status_code=204)


def event(kind: str, text: str | list[dict]) -> str:
    data = json.dumps({"type": kind, "text": text}, ensure_ascii=False)
    return f"data: {data}\n\n"


def error_message(exc: Exception) -> str:
    # SDK 异常可能包含请求地址、密钥片段和服务端响应。
    if isinstance(exc, AuthenticationError):
        return "模型服务鉴权失败，请检查 .env 中的密钥并重新启动。"
    if isinstance(exc, RateLimitError):
        return "模型服务达到请求限额，请稍后重试。"
    if isinstance(exc, APIStatusError) and exc.status_code == 402:
        return "模型服务拒绝请求（HTTP 402），请检查当前 API 密钥所属账户的可用余额和计费状态。"
    if isinstance(exc, APITimeoutError):
        return "等待模型响应超时，请重试。"
    if isinstance(exc, APIConnectionError):
        return "无法连接到模型服务，请检查网络和模型地址。"
    return "未能获得完整回复，请检查模型配置或稍后重试。"


@router.post("/chat")
async def chat(body: ChatRequest, session: ChatSession = Depends(exclusive_session)):
    """在线程池中逐次读取 Agent，避免阻塞 FastAPI 事件循环。"""

    async def events():
        chunks = session.stream(body.message)
        parts = []
        try:
            async for chunk in iterate_in_threadpool(chunks):
                parts.append(chunk)
                yield event("delta", chunk)
            calls = session.trace.get(len(session.agent.get_history()) - 1, [])
            if calls:
                yield event("tools", calls)
            yield event("done", markdown.render("".join(parts)))
        except Exception as exc:
            yield event("error", error_message(exc))
        finally:
            chunks.close()

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
    )
