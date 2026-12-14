"""FastAPI 入口。应用与网页在同一个本地端口提供服务。"""

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import PlainTextResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .chat import router
from .session import ChatSession, create_agent

FRONTEND = Path(__file__).resolve().parents[1] / "frontend"


@asynccontextmanager
async def lifespan(app: FastAPI):
    agent = create_agent()
    app.state.session = ChatSession(agent)
    try:
        yield
    finally:
        agent.llm.client.close()


app = FastAPI(title="My Harness", lifespan=lifespan)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"])


@app.middleware("http")
async def local_requests(request: Request, call_next):
    origin = request.headers.get("origin")
    if origin and origin != str(request.base_url).rstrip("/"):
        return PlainTextResponse("仅接受同源请求", status_code=403)
    response = await call_next(request)
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Cache-Control"] = "no-store"
    return response


app.include_router(router)
app.mount("/", StaticFiles(directory=FRONTEND, html=True), name="frontend")
