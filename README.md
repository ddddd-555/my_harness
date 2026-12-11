# my_harness

`my_harness` 是一个手写的 Python Agent 框架，用来学习模型调用、对话历史、工具执行和 ReAct 循环。项目参考了《Hello-Agents》第 4、7 章，Agent 循环和工具注册由本项目实现，模型请求通过 OpenAI Python SDK 发送到兼容 Chat Completions 的服务。 [参考教材](https://github.com/datawhalechina/hello-agents)

## v0.1.0

- `MySimpleAgent` 支持多轮对话、查看历史和流式输出。传入系统提示词和工具注册表并设置 `enable_tool=True` 后，`run()` 可以通过 `[TOOL_CALL:...]` 请求工具。
- `react_v2.py` 中的 `ReActAgent` 按 `Thought → Action → Observation` 循环执行工具，通过 `Finish[...]` 返回答案，并设有最大步数。
- `ToolRegistry` 可以登记函数和 `Tool` 对象。当前 `execute_tool()` 执行 `Tool` 对象，Tavily 网页搜索走这个入口。计算器可以作为普通 Python 函数直接使用。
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

## 快速运行

**计算器**可在填写 API Key 前运行。下例应输出 `5`。

```powershell
python -c "from my_harness.tools.calculator_tool import calculator; print(calculator('2+3'))"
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
| [`src/my_harness/llm/`](src/my_harness/llm/) | `MYLLM` 的 Chat Completions 适配和流式响应处理 |
| [`src/my_harness/core/`](src/my_harness/core/) | `Agent` 基类、`Message` 和 `Config` |
| [`src/my_harness/agents/`](src/my_harness/agents/) | 基础对话、ReAct 和其他 Agent 练习原型 |
| [`src/my_harness/tools/`](src/my_harness/tools/) | 工具接口、注册表、计算器和网页搜索 |
| [`src/my_harness/memory/`](src/my_harness/memory/) | 后续记忆系统的目录骨架 |
