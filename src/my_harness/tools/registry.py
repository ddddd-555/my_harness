import json
import re
from typing import Any, Callable

from .tool_base import Tool

class ToolRegistry:
    """按名称登记、描述和执行工具。

    MySimpleAgent 通过注册表生成工具提示词、查找 Tool 对象或执行
    计算器函数。应用也可直接调用注册表测试工具。

    Examples:
        使用计算器模块提供的注册表直接计算表达式。

            registry = create_calculator_registry()
            assert registry.execute_tool("my_calculator", "2 + 3") == "5"
    """

    def __init__(self):
        """创建存放 Tool 对象和函数的两个空字典。

        create_calculator_registry() 和应用代码先创建注册表，再按需注册工具。

        Examples:
            >>> registry = ToolRegistry()
            >>> registry.register_func("echo", "回显输入", lambda text: text)
            方法 'echo' 注册成功
            >>> registry.execute_tool("echo", "你好")
            '你好'
        """
        self._tools: dict[str, Tool] = {}
        #self._tools: [工具名: 工具对象]
        self._functions: dict[str, dict[str, Any]] = {}
        #self._functions: [工具名: [函数描述: 函数对象]]

    def register_tool(self, tool: Tool):
        """按名称注册一个 Tool 对象。

        MySimpleAgent.add_tool() 用它把工具加入注册表。重复注册同名
        Tool 对象时覆盖旧对象。当_functions中有同名函数时，取消注册并打印警告。

        Args:
            tool: 已实现 Tool.run() 和 Tool.get_params() 的实例。

        Examples:
            假设 echo_tool 是已实现的工具实例。

                registry.register_tool(echo_tool)
                assert registry.get_tool(echo_tool.name) is echo_tool
        """
        if tool.name in self._tools:
            print(f"工具 '{tool.name}' 已存在，即将覆盖")
        if tool.name in self._functions:
            print(f"存在同名函数 '{tool.name}'，取消注册")
            return
        self._tools[tool.name] = tool
        print(f"工具 '{tool.name}' 注册成功")

    def register_func(self, name: str, description: str, func: Callable[[str],str]):
        """把普通 Python 函数注册为工具。

        应用可用它注册接收一段文本的简单函数。
        重复注册同名函数时覆盖之前的条目。若_tools中有同名工具，取消注册并打印警告。

        Args:
            name: 工具的注册名。
            description: 加入提示词的工具用途说明。
            func: 接收字符串参数并返回字符串结果的工具函数。

        Examples:
            往已有注册表中加入一个回显函数。

                registry.register_func("echo", "回显输入", lambda text: text)
                assert registry.execute_tool("echo", "你好") == "你好"
        """
        if name in self._functions:
            print(f"方法 '{name}' 已存在，即将覆盖")
        if name in self._tools:
            print(f"存在同名工具 '{name}'，取消注册")
            return
        self._functions[name] = {"description": description, 
                                "func": func}
        print(f"方法 '{name}' 注册成功")

    def get_tools_description(self) -> str:
        """生成供工具提示词使用的注册清单。

        应用用它展示已注册工具。模型使用 get_prompt_description() 获取参数说明。

        Returns:
            每行一个 "- 工具名: 描述" 的文本。列表为空时返回 "没有可用工具"。

        Examples:
            注册两个工具后，查看会发给模型的清单。

            >>> registry = ToolRegistry()
            >>> registry.register_func("echo", "回显输入", lambda text: text)
            方法 'echo' 注册成功
            >>> registry.register_func("uppercase", "将英文转为大写", str.upper)
            方法 'uppercase' 注册成功
            >>> print(registry.get_tools_description())
            - echo: 回显输入
            - uppercase: 将英文转为大写
        """
        descriptions = []

        for tool in self._tools.values():
            descriptions.append(f"- {tool.name}: {tool.description}")

        for name, info in self._functions.items():
            descriptions.append(f"- {name}: {info['description']}")

        return "\n".join(descriptions) if descriptions else "没有可用工具"

    def get_prompt_description(self) -> str:
        """为两个 Agent 的提示词补充参数名和类型，保留界面清单的原格式。"""
        lines = []
        for tool in self._tools.values():
            fields = ", ".join(
                f"{p.name}: {p.type}" + ("" if p.required else "（可选）")
                for p in tool.get_params()
            )
            lines.append(f"- {tool.name}: {tool.description}（参数 {fields or '无'}）")
        for name, info in self._functions.items():
            lines.append(f"- {name}: {info['description']}")
        return "\n".join(lines) or "没有可用工具"

    @staticmethod
    def _parse_params(tool: Tool, args: str | dict[str, Any]) -> dict[str, Any]:
        """根据 get_params() 转换本次调用。单参数支持纯文本，多参数支持命名输入。

        Examples:
            >>> ToolRegistry._parse_params(CalculatorTool(), "17*23")
            {'expression': '17*23'}
        """
        fields = {p.name: p for p in tool.get_params()}
        if isinstance(args, dict):
            values = args.copy()
        elif isinstance(args, str):
            text = args.strip()
            key, sep, value = text.partition("=")
            if text.startswith("{"):
                values = json.loads(text)
            elif len(fields) == 1:
                name = next(iter(fields))
                # 只剥离声明过的前缀，保留搜索词、URL 中的等号和逗号。
                values = {name: value.strip() if sep and key.strip() == name else text}
            else:
                values = {}
                pairs = re.split(r",\s*(?=\w+\s*=)", text) if text else []
                for pair in pairs:
                    key, sep, value = pair.partition("=")
                    if not sep:
                        raise ValueError("请使用 key=value 或 JSON 对象")
                    values[key.strip()] = value.strip()
        else:
            raise ValueError("参数应为字符串或字典")

        unknown = values.keys() - fields.keys()
        if unknown:
            raise ValueError(f"未知参数 {', '.join(sorted(unknown))}")
        for name, field in fields.items():
            if name not in values:
                if field.required:
                    raise ValueError(f"缺少参数 {name}")
                if field.default is not None:
                    values[name] = field.default
                continue
            value = values[name]
            if isinstance(value, str) and field.type != "string":
                try:
                    value = json.loads(value)
                except ValueError:
                    raise ValueError(f"{name} 应为 {field.type}") from None
            types = {"string": (str,), "integer": (int,), "number": (int, float),
                     "boolean": (bool,), "object": (dict,), "array": (list,), "null": (type(None),)}
            if type(value) not in types[field.type] or (field.required and isinstance(value, str) and not value.strip()):
                raise ValueError(f"请检查参数 {name}，预期类型为 {field.type}")
            values[name] = value
        return values

    def execute_tool(self, name: str, args: str | dict[str, Any]) -> str:
        """统一执行 Simple 和 ReAct 解析出的工具请求。

        Args:
            name: 注册名。
            args: 单个输入、命名参数文本、JSON 对象文本或字典。

        Returns:
            工具结果或供模型修正调用的错误提示。普通函数仍接收字符串。

        Examples:
            >>> registry = create_calculator_registry()
            >>> registry.execute_tool("my_calculator", "2 + 3")
            '5'
        """
        tool = self._tools.get(name)
        if tool is not None:
            try:
                params = self._parse_params(tool, args)
            except ValueError as exc:
                return f"工具 '{name}' 参数错误: {exc}"
            return tool.run(params)
        if name in self._functions:
            if not isinstance(args, str):
                return f"函数 '{name}' 只接受字符串"
            return self._functions[name]["func"](args)
        return f"工具 '{name}' 不存在"

    def get_tool_counts(self) -> int:
        """统计已登记的工具条目数。

        应用或调试代码可以用它检查注册状态。

        Returns:
            Tool 对象条目数与函数条目数之和。同名的两类条目分别计数。

        Examples:
            在空注册表中登记一个函数。

                registry = ToolRegistry()
                registry.register_func("echo", "回显输入", lambda text: text)
                assert registry.get_tool_counts() == 1
        """
        return len(self._tools) + len(self._functions)

    def get_tool(self, name: str) -> Tool:
        """按名称读取一个已注册的 Tool 对象。

        MySimpleAgent._execute_tool_call() 在把参数解析成字典后用它取出
        工具对象，再调用其 run()。函数工具由 execute_tool() 分派。

        Args:
            name: Tool 对象的注册名。

        Returns:
            注册表中保存的原 Tool 实例。

        Raises:
            Exception: 对象注册表中找不到该名称。

        Examples:
            假设 echo_tool 已通过 register_tool() 注册。

                tool = registry.get_tool(echo_tool.name)
                assert tool is echo_tool
        """
        tool = self._tools.get(name)
        if tool:
            return tool
        else:
            raise Exception(f"工具 '{name}' 不存在")

    def unregister_tool(self, name: str) -> None:
        """按名称删除一个已注册的 Tool 对象。

        MySimpleAgent.remove_tool() 调用此方法，从注册表中移除指定工具。

        Args:
            name: 要删除的 Tool 对象的注册名。

        Raises:
            Exception: 对象注册表中找不到该名称。

        Examples:
            从同时有计算器和回显工具的注册表中移除回显工具。

                registry = create_calculator_registry()
                registry.register_tool(echo_tool)
                registry.unregister_tool(echo_tool.name)
                assert registry.execute_tool("my_calculator", "2 + 3") == "5"
        """
        if self._tools.get(name):
            del self._tools[name]
        else:
            raise Exception(f"工具 '{name}' 不存在")

    def unregister_func(self, name: str) -> None:
        """按名称删除一个已注册的函数工具。

        应用在更新可用工具清单时调用此方法，按注册名撤下一个函数工具。

        Args:
            name: 要删除的函数工具的注册名。

        Raises:
            Exception: 函数注册表中找不到该名称。

        Examples:
            移除 echo 后，仍可执行同一注册表中的 uppercase。

                registry = ToolRegistry()
                registry.register_func("echo", "回显输入", lambda text: text)
                registry.register_func("uppercase", "将英文转为大写", str.upper)
                registry.unregister_func("echo")
                assert registry.get_tool_counts() == 1
                assert registry.execute_tool("uppercase", "hello") == "HELLO"
        """
        if self._functions.get(name):
            del self._functions[name]
        else:
            raise Exception(f"函数 '{name}' 不存在")

    def list_tools(self) -> list[dict[str, str]]:
        """返回已注册工具和函数的名称及说明，供应用展示。

        Examples:
            >>> registry.list_tools()[0]["name"]
            'my_calculator'
        """
        items = [{"name": t.name, "description": t.description} for t in self._tools.values()]
        items.extend({"name": name, "description": f["description"]}
                     for name, f in self._functions.items())
        return items
