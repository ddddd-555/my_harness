# my_harness

`my_harness` 是一个手写的 Python Agent 框架，用来学习模型调用、对话历史、工具执行和 ReAct 循环。项目参考了《Hello-Agents》第 4、7 章，Agent 循环和工具注册由本项目实现，模型请求通过 OpenAI Python SDK 发送到兼容 Chat Completions 的服务。 [参考教材](https://github.com/datawhalechina/hello-agents)

## v0.1.0

- `MySimpleAgent` 支持多轮对话、查看历史和流式输出。注册工具且允许工具调用时，`run()` 可以通过 `[TOOL_CALL:...]` 请求工具。
- `react_v2.py` 中的 `ReActAgent` 按 `Thought → Action → Observation` 循环执行工具，通过 `Finish[...]` 返回答案，并设有最大步数。
- `ToolRegistry` 可以登记函数和 `Tool` 对象。`execute_tool()` 根据 `get_params()` 将工具输入整理成字典，普通函数仍接收字符串。搜索和计算器分别注册为 `tavily_search` 和 `my_calculator`。
- `ReflectionAgent` 和 `Plan_SolveAgent` 保留为第 4 章的练习原型。

对话历史保存在当前 Agent 实例的内存中。持久化记忆、RAG 和上下文管理的学习计划见 [LearningRoute.md](LearningRoute.md)。

## 安装与配置

需要 Python 3.12 或更新版本。在 `my_harness` 项目根目录运行以下 PowerShell 命令，使用当前 `python` 对应的环境安装项目和依赖。

```powershell
python --version
python -m pip install -e .
if (-not (Test-Path -LiteralPath .env)) {
    Copy-Item -LiteralPath .env.example -Destination .env
}
```

在本地 `.env` 中填写模型服务配置。

| 环境变量 | 用途 |
| --- | --- |
| `LLM_MODEL_ID` | 服务商提供的聊天模型 ID |
| `LLM_API_KEY` | 该模型服务的 API Key |
| `LLM_BASE_URL` | 该服务的 OpenAI 兼容 API 根地址 |
| `LLM_TIMEOUT` | 模型请求超时时间，默认 60 秒 |
| `TAVILY_API_KEY` | 使用 Tavily 网页搜索时填写 |

在自己的 Python 入口中，先调用 `load_dotenv()`，再创建 `MYLLM()`。模板里的 `DEBUG`、`LOG_LEVEL`、`TEMPERATURE` 和 `MAX_TOKENS` 在显式调用 `Config.from_env()` 时读取。真实密钥放在 Git 忽略的 `.env` 中，仓库仅包含空白密钥模板 [`.env.example`](.env.example)。

## 桌面对话调试

Windows 下双击项目根目录的 [start.bat](start.bat) 打开窗口。按 Enter 发送，Shift + Enter 换行。左上角可以切换 MySimpleAgent 和 ReActAgent（来自 `react_v2.py`）。窗口内每个 Agent 分别保留对话、草稿和注册表。清空历史只删除当前 Agent 的问答和调用记录，保留已注册工具。关闭窗口后这些状态都会丢失。

点击右上角的“工具”，注册 `my_calculator`，再点“显示已注册工具”核对注册表。发送“请调用 my_calculator 计算 17*23”，展开回答上方的“工具调用”即可检查输入和执行结果。模型直接作答时没有调用记录。注册 `tavily_search` 前需配置 `TAVILY_API_KEY`，界面只检查配置是否存在，不验证额度或联网状态。

应用从 [available_agents.py](src/my_harness/catalog/available_agents.py) 和 [available_tools.py](src/my_harness/catalog/available_tools.py) 读取目录。新增 Agent 需接受 `name`、`llm`、`tool_registry` 关键字参数。工具需可无参构造，目录键与工具名一致。符合这些约定的组件登记后重启窗口即可显示。

首次在新机器上运行时，需要安装 Edge WebView2 运行时、配置上面的 `.env`，并在项目根目录用 PowerShell 创建虚拟环境，安装桌面依赖。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[desktop]"
```

修改 `src/my_harness/` 下的 Python 代码后，重启窗口即可加载改动。如果需要看到 Agent 中的 `print()` 输出，可以在项目根目录运行 `.\.venv\Scripts\python.exe -m app.launcher`。

### 消息如何经过 FastAPI

[launcher.py](app/launcher.py) 在本机空闲端口启动 Uvicorn，随后打开 pywebview 窗口。[main.py](app/backend/main.py) 负责挂载前端，并在 FastAPI 的 `lifespan` 中创建会话。前端和 API 使用同一端口。

| [chat.py](app/backend/chat.py) 中的接口 | 与 Agent 的关系 |
| --- | --- |
| `GET /api/agents` | 从目录读取 Agent 标识和类名 |
| `PUT /api/agents/current/{agent_id}` | 首次选择时创建实例，切回时复用 |
| `GET /api/tools` | 查看目录、注册状态和缺失配置 |
| `GET /api/tools/registered` | 读取当前实例的 `list_tools()` 和 `get_tools_description()` |
| `PUT /api/tools/registered/{name}`、`DELETE /api/tools/registered/{name}` | 注册或注销指定工具 |
| `GET /api/session` | 读取 Agent 名称、模型名、忙碌状态和 `get_history()` 中已完成的问答 |
| `POST /api/chat` | 接收 `{"message":"我叫什么？"}`，在线程池中迭代 `run_stream_return()`，用 SSE 逐段返回文本，最后返回渲染好的 Markdown 或错误提示 |
| `DELETE /api/session` | 调用当前实例的 `clear_history()` |

前端每次只发送新问题。历史拼接和完整问答的写入由 [MySimpleAgent.run_stream_return()](src/my_harness/agents/simple.py) 完成。生成期间会拒绝新的发送和清空请求。点击停止会断开本轮响应，若模型正在等待网络数据，可能需要等当前读取结束才能再次发送。

桌面默认创建不带工具的 MySimpleAgent。普通聊天逐段返回，允许工具且注册表非空时，先执行工具循环，再一次返回最终答案。ReAct V2 通过基类的 `run_stream_return()` 一次返回答案。[session.py](app/backend/session.py) 中的 `DesktopRegistry` 复用框架的工具执行方法，记录工具名、原始输入和返回值。完成一轮后，FastAPI 用 SSE 的 `tools` 事件发送记录。记录仅供查看，不追加到下一轮的模型消息。

离线测试使用模拟的模型响应。执行 `.\.venv\Scripts\python.exe -m unittest discover -s tests -p test_desktop.py -v -b` 即可检查对话历史、异常与中断处理。

## 快速运行

**计算器**可在填写 API Key 前运行。下例应输出 `5`。

```powershell
python -c "from my_harness.tools.calculator import calculator; print(calculator('2+3'))"
```

**多轮对话**可以把下面的代码放入项目根目录的 Python 脚本。第二次 `run()` 会把第一次的问答带进模型请求。

```python
from dotenv import load_dotenv

from my_harness.agents.simple import MySimpleAgent
from my_harness.llm.openai_compatible import MYLLM

load_dotenv(".env")

agent = MySimpleAgent(name="学习助手", llm=MYLLM(), system_prompt="请简洁回答。")
agent.run("我正在学习 Python Agent 开发。")
agent.run("我正在学习什么？")
agent.display_history()
```

**ReAct 搜索**使用同一份模型配置。填写 `TAVILY_API_KEY` 后运行交互示例，输入 `_Q` 退出。

```powershell
python -m my_harness.agents.react_v2
```

## 代码结构

| 目录 | 职责 |
| --- | --- |
| [`app/backend/`](app/backend/) | FastAPI 入口、会话管理和聊天接口 |
| [`app/frontend/`](app/frontend/) | 纯 HTML、CSS 和 JavaScript 聊天界面 |
| [`src/my_harness/llm/`](src/my_harness/llm/) | `MYLLM` 的 Chat Completions 适配和流式响应处理 |
| [`src/my_harness/core/`](src/my_harness/core/) | `Agent` 基类、`Message` 和 `Config` |
| [`src/my_harness/agents/`](src/my_harness/agents/) | 基础对话、ReAct 和其他 Agent 练习原型 |
| [`src/my_harness/tools/`](src/my_harness/tools/) | 工具接口、注册表、计算器和网页搜索 |
| [`src/my_harness/memory/`](src/my_harness/memory/) | 后续记忆系统的目录骨架 |
