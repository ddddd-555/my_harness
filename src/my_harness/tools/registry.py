from pydantic import BaseModel
from typing import Any, Optional, Callable

from .tool_base import Tool

class ToolRegistry:
    """按名称登记、描述和执行工具。

    MysimpleAgent 通过注册表生成工具提示词、查找 Tool 对象或执行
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
            工具 'echo' 注册成功
            >>> registry.execute_tool("echo", "你好")
            '你好'
        """
        self._tools: dict[str, Tool] = {}
        #self._tools: [工具名: 工具对象]
        self._functions: dict[str, dict[str, Any]] = {}
        #self._functions: [工具名: [函数描述: 函数对象]]

    def register_tool(self, tool: Tool):
        """按名称注册一个 Tool 对象。

        MysimpleAgent.add_tool() 用它把工具加入注册表。重复注册同名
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

        create_calculator_registry() 用它让模型和 Agent 能按名称找到计算器。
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

        MysimpleAgent 在初始化时用它判断有无可用工具，并在
        _get_enhanced_system_prompt() 中把清单发送给模型。

        Returns:
            每行一个 "- 工具名: 描述" 的文本。列表为空时返回 "没有可用工具"。

        Examples:
            注册两个工具后，查看会发给模型的清单。

            >>> registry = ToolRegistry()
            >>> registry.register_func("echo", "回显输入", lambda text: text)
            工具 'echo' 注册成功
            >>> registry.register_func("uppercase", "将英文转为大写", str.upper)
            工具 'uppercase' 注册成功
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

    def execute_tool(self, name: str, args: str | dict[str, Any]) -> str:
        """根据名称找到工具并传入本次参数。

        MysimpleAgent._execute_tool_call() 用它运行计算器，计算器示例也
        通过它测试函数注册与执行。Tool 对象走 run()，函数条目执行已注册的函数。

        Args:
            name: 要执行的工具名称。
            args: 原样转交给工具的参数。Tool 对象通常接收字典，函数工具接收字符串。

        Returns:
            Tool.run() 或注册函数返回的结果。

        Raises:
            Exception: 工具未注册，或 Tool 对象和函数使用了同一个名称。
                工具执行时抛出的异常也会传给调用方。

        Examples:
            假设 registry 已通过 create_calculator_registry() 注册计算器。

            >>> registry.execute_tool("my_calculator", "2 + 3")
            '5'
        """
        if self._tools.get(name) and self._functions.get(name):
            raise Exception(f"工具 '{name}' 名称冲突")
        
        if self._tools.get(name):
            return self._tools[name].run(args)

        elif self._functions.get(name):
            return f"不存在工具 '{name}'，只存在函数 '{name}'，请检查使用是否正确"
        
        else:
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

        MysimpleAgent._execute_tool_call() 在把参数解析成字典后用它取出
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

        MysimpleAgent.remove_tool() 调用此方法，从注册表中移除指定工具。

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

