warning: in the working copy of 'LearningRoute.md', LF will be replaced by CRLF the next time Git touches it
warning: in the working copy of 'README.md', LF will be replaced by CRLF the next time Git touches it
warning: in the working copy of 'pyproject.toml', LF will be replaced by CRLF the next time Git touches it
warning: in the working copy of 'src/my_harness/agents/react.py', LF will be replaced by CRLF the next time Git touches it
warning: in the working copy of 'src/my_harness/agents/react_v2.py', LF will be replaced by CRLF the next time Git touches it
warning: in the working copy of 'src/my_harness/agents/simple.py', LF will be replaced by CRLF the next time Git touches it
warning: in the working copy of 'src/my_harness/agents/test_simple_agent.py', LF will be replaced by CRLF the next time Git touches it
warning: in the working copy of 'src/my_harness/core/agent.py', LF will be replaced by CRLF the next time Git touches it
warning: in the working copy of 'src/my_harness/tools/registry.py', LF will be replaced by CRLF the next time Git touches it
warning: in the working copy of 'src/my_harness/tools/test_my_calculator.py', LF will be replaced by CRLF the next time Git touches it
warning: in the working copy of 'src/my_harness/tools/tool_base.py', LF will be replaced by CRLF the next time Git touches it
[1mdiff --git a/LearningRoute.md b/LearningRoute.md[m
[1mindex 1b8b884..f394dcc 100644[m
[1m--- a/LearningRoute.md[m
[1m+++ b/LearningRoute.md[m
[36m@@ -2,7 +2,7 @@[m
 [m
 跟随《Hello-Agents》手写的 Agent 框架练习。第 4、7 章用于实现框架，第 6 章用于对照状态和流程控制的设计。当前目标是弄懂 Agent 的执行过程，并用自己的框架实现第 15 章赛博小镇。[m
 [m
[31m-已有基础对话、工具注册与执行，以及第 4 章的三种 Agent 原型。接下来先重写 ReAct，再补足小镇需要的记忆和上下文管理。[m
[32m+[m[32m已有基础对话、工具注册与执行，以及 `react_v2.py` 中的 ReAct 循环。当前先[整理框架并接入桌面应用](#框架整理进度)，再学习第 8、9 章的记忆和上下文管理。[m
 [m
 ## 目录职责[m
 [m
[36m@@ -12,21 +12,52 @@[m
 | `src/my_harness/llm/` | 约定模型调用接口，在适配器中处理 SDK 或 HTTP 通信。 |[m
 | `src/my_harness/agents/` | 实现基础对话、ReAct、先规划后执行，以及迭代反思。 |[m
 | `src/my_harness/tools/` | 定义工具及参数，管理工具注册、查找和执行。 |[m
[31m-| `src/my_harness/memory/` | 定义记忆接口，提供近期对话窗口和 SQLite 持久化。 |[m
[32m+[m[32m| `src/my_harness/memory/` | 定义记忆接口，提供近期对话窗口和基于 SQLAlchemy 的 SQLite 持久化。 |[m
 | `tests/` 和 `examples/` | 存放框架测试和独立运行的最小示例。 |[m
 [m
 ## 学习路径[m
 [m
[31m-1. **基础对话与工具调用（第 4.1.3、7.2、7.3、7.4.1、7.5.1 节）。** 封装模型客户端，定义 `Message`、`Config` 和 `Agent`，用 `MysimpleAgent` 组装消息并保存问答。用两轮对话确认历史进入了下一次模型请求，再用计算器验证工具注册、执行与结果回传。[m
[32m+[m[32m1. **基础对话与工具调用（第 4.1.3、7.2、7.3、7.4.1、7.5.1 节）。** 封装模型客户端，定义 `Message`、`Config` 和 `Agent`，用 `MySimpleAgent` 组装消息并保存问答。用两轮对话确认历史进入了下一次模型请求，再用计算器验证工具注册、执行与结果回传。[m
 2. **重写 ReAct（第 4.2、7.4.2 节）。** 复用 `MYLLM` 和 `ToolRegistry`，用模拟模型跑通动作解析、工具执行、观察结果回传和结束条件。验证工具不存在、模型输出格式错误和达到步数上限时的行为。Reflection 和 Plan-and-Solve 保留第 4 章的原型，框架化重写留待以后。[m
[31m-3. **实现 NPC 记忆（第 8.2.1、8.2.4、8.2.5 节）。** 先实现近期对话和可持久化的历史记忆。写入和检索时按 NPC 与玩家隔离。需要复现教材里的语义检索时，再读第 8.3.1、8.3.2 节。[m
[31m-4. **组装模型上下文（第 9.2.1、9.3.3 节）。** 从近期对话和相关旧记忆中选出本轮需要的内容，再与 NPC 人设、关系状态和当前输入组装成 `messages`。第一版先限制历史和检索结果的数量，随实际需要再加入压缩策略。[m
[31m-5. **完成赛博小镇（第 15 章）。** 用 `MysimpleAgent` 跑通一个有记忆的 NPC，再接入好感度、游戏状态和 Godot。框架提供通用的记忆存取和上下文组装，小镇应用负责 NPC 人设和游戏规则。[m
[32m+[m[32m3. **整理框架并接入桌面应用（当前阶段）**。统一 Agent 和工具接口，建立可用组件目录，在窗口中切换 Agent、管理工具。详见下方[框架整理进度](#框架整理进度)。[m
[32m+[m[32m4. **实现 NPC 记忆（第 8.2.1、8.2.4、8.2.5 节）。** 先实现近期对话和可持久化的历史记忆。写入和检索时按 NPC 与玩家隔离。需要复现教材里的语义检索时，再读第 8.3.1、8.3.2 节。[m
[32m+[m[32m5. **组装模型上下文（第 9.2.1、9.3.3 节）。** 从近期对话和相关旧记忆中选出本轮需要的内容，再与 NPC 人设、关系状态和当前输入组装成 `messages`。第一版先限制历史和检索结果的数量，随实际需要再加入压缩策略。[m
[32m+[m[32m6. **完成赛博小镇（第 15 章）。** 用 `MySimpleAgent` 跑通一个有记忆的 NPC，再接入好感度、游戏状态和 Godot。框架提供通用的记忆存取和上下文组装，小镇应用负责 NPC 人设和游戏规则。[m
 [m
 用一条对话验证第 8、9 章的实现。玩家 A 告诉 NPC「我喜欢蓝色」，重启后再问「我会喜欢哪种颜色的礼物？」检查本轮 `messages` 里是否有取回的偏好，并用玩家 B 发起同样的请求，确认不会取到 A 的记录。保留可复现的测试和运行步骤，方便在面试中讲清楚记忆如何从存储进入模型请求。[m
 [m
[32m+[m[32m## 框架整理进度[m
[32m+[m
[32m+[m[32m本轮只维护 `MySimpleAgent` 和 `react_v2.py` 中的 `ReActAgent`（下称 ReActAgentV2）。早期原型保留在原目录。框架代码由自己手写，FastAPI 和前端由 Codex 负责。[m
[32m+[m
[32m+[m[32m### 1. 统一 Agent 和工具接口[m
[32m+[m
[32m+[m[32m- [x] 核对现有调用链。桌面端使用 `MySimpleAgent.run_stream_return()`，启用工具且注册表非空时复用 `run()` 的工具循环。[m
[32m+[m[32m- [x] 离线验证两个 Agent 调用搜索时，注册表都将输入整理为 `{"query": "Python"}`。[m
[32m+[m[32m- [x] 在 `core/agent.py` 为每个实例提供 `tool_registry`，通过注册表增删和查询工具。让两个 Agent 接受相同的公共初始化参数，保留 ReAct 的 `max_steps`。[m
[32m+[m[32m- [x] 统一 `run() -> str` 和 `run_stream_return() -> Iterator[str]`。基类默认一次产出完整答案，支持流式的子类逐段产出。确保 Simple 启用工具时也能进入工具循环。[m
[32m+[m[32m- [x] 约定 `Tool.run(params)` 接收字典。让两个 Agent 将搜索输入转换为 `{"query": "Python"}`，通过 `ToolRegistry.execute_tool()` 执行。统一提示词、参数解析和注册表中的工具名 `tavily_search`。[m
[32m+[m[32m- [x] 让 `SearchTool` 从字典取出 `query` 再调用搜索函数，将计算器函数封装成接收 `expression` 的 `CalculatorTool`。[m
[32m+[m
[32m+[m[32m### 2. 建立可用组件目录[m
[32m+[m
[32m+[m[32m- [x] 在 `catalog/available_agents.py` 登记两个 Agent 的类，首次选择时创建实例。[m
[32m+[m[32m- [x] 在 `catalog/available_tools.py` 登记搜索和计算器工具。区分已登记、配置就绪、已注册到当前 Agent 三种状态。[m
[32m+[m[32m- [x] 用离线测试验证两个 Agent 都能调用同一工具并利用结果回答。再验证缺少参数、工具未注册和注销后的行为。[m
[32m+[m
[32m+[m[32m### 3. 接入桌面应用[m
[32m+[m
[32m+[m[32m- [x] 已接入 MySimpleAgent 的单会话窗口，支持流式显示、停止生成和清空历史。[m
[32m+[m[32m- [x] 前端通过 FastAPI 获取可选 Agent 并切换实例。每个 Agent 独立保留已有问答、草稿和已注册工具。[m
[32m+[m[32m- [x] 展示可用工具、配置状态和当前注册清单。“显示已注册工具”读取当前实例的 `tool_registry.get_tools_description()`。[m
[32m+[m[32m- [x] 支持注册、注销工具，并显示实际调用的工具名、输入和结果。[m
[32m+[m
[32m+[m[32m**验收练习**　在窗口中选择一个 Agent，注册计算器并确认清单包含它。输入“请调用计算器计算 17 × 23”，核对执行记录和结果 `391`。注销后确认清单和发送给模型的工具描述都已移除它。切换到另一个 Agent 重复验证。仅凭模型算对答案无法证明工具被调用。[m
[32m+[m
 ## 后续练习[m
 [m
[32m+[m[32m后续接入 Skills 和 MCP 时，复用组件登记与选择机制。MCP 工具可通过适配器接入工具注册表，Skills 的加载和上下文组装单独处理。[m
[32m+[m
 第 14 章深度研究助手可作为后续应用练习。用框架接口完成规划、搜索、笔记、总结和报告，将研究步骤、提示词和 SSE 接口放在深度研究应用里。[m
 [m
 整个学习项目由自己实现 `my_harness` 的框架能力。第 14、15 章应用通过该包调用 Agent；模型 SDK 或 HTTP 客户端只在模型适配层使用。[m
[1mdiff --git a/README.md b/README.md[m
[1mindex dd101dc..2984b2f 100644[m
[1m--- a/README.md[m
[1m+++ b/README.md[m
[36m@@ -4,9 +4,9 @@[m
 [m
 ## v0.1.0[m
 [m
[31m-- `MySimpleAgent` 支持多轮对话、查看历史和流式输出。传入系统提示词和工具注册表并设置 `enable_tool=True` 后，`run()` 可以通过 `[TOOL_CALL:...]` 请求工具。[m
[32m+[m[32m- `MySimpleAgent` 支持多轮对话、查看历史和流式输出。注册工具且允许工具调用时，`run()` 可以通过 `[TOOL_CALL:...]` 请求工具。[m
 - `react_v2.py` 中的 `ReActAgent` 按 `Thought → Action → Observation` 循环执行工具，通过 `Finish[...]` 返回答案，并设有最大步数。[m
[31m-- `ToolRegistry` 可以登记函数和 `Tool` 对象。当前 `execute_tool()` 执行 `Tool` 对象，Tavily 网页搜索走这个入口。计算器可以作为普通 Python 函数直接使用。[m
[32m+[m[32m- `ToolRegistry` 可以登记函数和 `Tool` 对象。`execute_tool()` 根据 `get_params()` 将工具输入整理成字典，普通函数仍接收字符串。搜索和计算器分别注册为 `tavily_search` 和 `my_calculator`。[m
 - `ReflectionAgent` 和 `Plan_SolveAgent` 保留为第 4 章的练习原型。[m
 [m
 对话历史保存在当前 Agent 实例的内存中。持久化记忆、RAG 和上下文管理的学习计划见 [LearningRoute.md](LearningRoute.md)。[m
[36m@@ -35,12 +35,50 @@[m [mif (-not (Test-Path -LiteralPath .env)) {[m
 [m
 在自己的 Python 入口中，先调用 `load_dotenv()`，再创建 `MYLLM()`。模板里的 `DEBUG`、`LOG_LEVEL`、`TEMPERATURE` 和 `MAX_TOKENS` 在显式调用 `Config.from_env()` 时读取。真实密钥放在 Git 忽略的 `.env` 中，仓库仅包含空白密钥模板 [`.env.example`](.env.example)。[m
 [m
[32m+[m[32m## 桌面对话调试[m
[32m+[m
[32m+[m[32mWindows 下双击项目根目录的 [start.bat](start.bat) 打开窗口。按 Enter 发送，Shift + Enter 换行。左上角可以切换 MySimpleAgent 和 ReActAgent（来自 `react_v2.py`）。窗口内每个 Agent 分别保留对话、草稿和注册表。清空历史只删除当前 Agent 的问答和调用记录，保留已注册工具。关闭窗口后这些状态都会丢失。[m
[32m+[m
[32m+[m[32m点击右上角的“工具”，注册 `my_calculator`，再点“显示已注册工具”核对注册表。发送“请调用 my_calculator 计算 17*23”，展开回答上方的“工具调用”即可检查输入和执行结果。模型直接作答时没有调用记录。注册 `tavily_search` 前需配置 `TAVILY_API_KEY`，界面只检查配置是否存在，不验证额度或联网状态。[m
[32m+[m
[32m+[m[32m应用从 [available_agents.py](src/my_harness/catalog/available_agents.py) 和 [available_tools.py](src/my_harness/catalog/available_tools.py) 读取目录。新增 Agent 需接受 `name`、`llm`、`tool_registry` 关键字参数。工具需可无参构造，目录键与工具名一致。符合这些约定的组件登记后重启窗口即可显示。[m
[32m+[m
[32m+[m[32m首次在新机器上运行时，需要安装 Edge WebView2 运行时、配置上面的 `.env`，并在项目根目录用 PowerShell 创建虚拟环境，安装桌面依赖。[m
[32m+[m
[32m+[m[32m```powershell[m
[32m+[m[32mpython -m venv .venv[m
[32m+[m[32m.\.venv\Scripts\python.exe -m pip install -e ".[desktop]"[m
[32m+[m[32m```[m
[32m+[m
[32m+[m[32m修改 `src/my_harness/` 下的 Python 代码后，重启窗口即可加载改动。如果需要看到 Agent 中的 `print()` 输出，可以在项目根目录运行 `.\.venv\Scripts\python.exe -m app.launcher`。[m
[32m+[m
[32m+[m[32m### 消息如何经过 FastAPI[m
[32m+[m
[32m+[m[32m[launcher.py](app/launcher.py) 在本机空闲端口启动 Uvicorn，随后打开 pywebview 窗口。[main.py](app/backend/main.py) 负责挂载前端，并在 FastAPI 的 `lifespan` 中创建会话。前端和 API 使用同一端口。[m
[32m+[m
[32m+[m[32m| [chat.py](app/backend/chat.py) 中的接口 | 与 Agent 的关系 |[m
[32m+[m[32m| --- | --- |[m
[32m+[m[32m| `GET /api/agents` | 从目录读取 Agent 标识和类名 |[m
[32m+[m[32m| `PUT /api/agents/current/{agent_id}` | 首次选择时创建实例，切回时复用 |[m
[32m+[m[32m| `GET /api/tools` | 查看目录、注册状态和缺失配置 |[m
[32m+[m[32m| `GET /api/tools/registered` | 读取当前实例的 `list_tools()` 和 `get_tools_description()` |[m
[32m+[m[32m| `PUT /api/tools/registered/{name}`、`DELETE /api/tools/registered/{name}` | 注册或注销指定工具 |[m
[32m+[m[32m| `GET /api/session` | 读取 Agent 名称、模型名、忙碌状态和 `get_history()` 中已完成的问答 |[m
[32m+[m[32m| `POST /api/chat` | 接收 `{"message":"我叫什么？"}`，在线程池中迭代 `run_stream_return()`，用 SSE 逐段返回文本，最后返回渲染好的 Markdown 或错误提示 |[m
[32m+[m[32m| `DELETE /api/session` | 调用当前实例的 `clear_history()` |[m
[32m+[m
[32m+[m[32m前端每次只发送新问题。历史拼接和完整问答的写入由 [MySimpleAgent.run_stream_return()](src/my_harness/agents/simple.py) 完成。生成期间会拒绝新的发送和清空请求。点击停止会断开本轮响应，若模型正在等待网络数据，可能需要等当前读取结束才能再次发送。[m
[32m+[m
[32m+[m[32m桌面默认创建不带工具的 MySimpleAgent。普通聊天逐段返回，允许工具且注册表非空时，先执行工具循环，再一次返回最终答案。ReAct V2 通过基类的 `run_stream_return()` 一次返回答案。[session.py](app/backend/session.py) 中的 `DesktopRegistry` 复用框架的工具执行方法，记录工具名、原始输入和返回值。完成一轮后，FastAPI 用 SSE 的 `tools` 事件发送记录。记录仅供查看，不追加到下一轮的模型消息。[m
[32m+[m
[32m+[m[32m离线测试使用模拟的模型响应。执行 `.\.venv\Scripts\python.exe -m unittest discover -s tests -p test_desktop.py -v -b` 即可检查对话历史、异常与中断处理。[m
[32m+[m
 ## 快速运行[m
 [m
 **计算器**可在填写 API Key 前运行。下例应输出 `5`。[m
 [m
 ```powershell[m
[31m-python -c "from my_harness.tools.calculator_tool import calculator; print(calculator('2+3'))"[m
[32m+[m[32mpython -c "from my_harness.tools.calculator import calculator; print(calculator('2+3'))"[m
 ```[m
 [m
 **多轮对话**可以把下面的代码放入项目根目录的 Python 脚本。第二次 `run()` 会把第一次的问答带进模型请求。[m
[36m@@ -69,6 +107,8 @@[m [mpython -m my_harness.agents.react_v2[m
 [m
 | 目录 | 职责 |[m
 | --- | --- |[m
[32m+[m[32m| [`app/backend/`](app/backend/) | FastAPI 入口、会话管理和聊天接口 |[m
[32m+[m[32m| [`app/frontend/`](app/frontend/) | 纯 HTML、CSS 和 JavaScript 聊天界面 |[m
 | [`src/my_harness/llm/`](src/my_harness/llm/) | `MYLLM` 的 Chat Completions 适配和流式响应处理 |[m
 | [`src/my_harness/core/`](src/my_harness/core/) | `Agent` 基类、`Message` 和 `Config` |[m
 | [`src/my_harness/agents/`](src/my_harness/agents/) | 基础对话、ReAct 和其他 Agent 练习原型 |[m
[1mdiff --git a/pyproject.toml b/pyproject.toml[m
[1mindex 4798610..bd0d9be 100644[m
[1m--- a/pyproject.toml[m
[1m+++ b/pyproject.toml[m
[36m@@ -8,6 +8,7 @@[m [mversion = "0.1.0"[m
 description = "A handwritten Python agent framework for learning tool use and ReAct."[m
 readme = "README.md"[m
 requires-python = ">=3.12"[m
[32m+[m
 dependencies = [[m
     "openai>=1,<3",[m
     "pydantic>=2,<3",[m
[36m@@ -15,6 +16,14 @@[m [mdependencies = [[m
     "tavily-python",[m
 ][m
 [m
[32m+[m[32m[project.optional-dependencies][m
[32m+[m[32mdesktop = [[m
[32m+[m[32m    "fastapi>=0.118,<1",[m
[32m+[m[32m    "uvicorn>