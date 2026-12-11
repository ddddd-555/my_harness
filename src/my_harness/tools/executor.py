from typing import Dict, Any

class ToolExecutor:
    """为 ReActAgent 登记和查找工具函数。

    ReActAgent 从这里取得可用工具名，并在解析完动作后取出对应函数，
    把方括号中的参数传给它。

    Attributes:
        tools: 工具字典，键是工具名，值包含说明和可调用对象。

    Examples:
        注册回显工具，再取出函数执行。

            executor = ToolExecutor()
            executor.registerTool("Echo", "回显输入", lambda text: text)
            assert executor.getTool("Echo")("你好") == "你好"
    """
    def __init__(self):
        """初始化 ReAct 工具函数的空字典。

        ReAct 命令行入口在注册搜索工具前调用它，再把实例传给 ReActAgent。

        Examples:
            >>> executor = ToolExecutor()
            >>> executor.registerTool("Echo", "回显输入", lambda text: text)
            工具 Echo 注册成功
            >>> executor.getTool("Echo")("你好")
            '你好'
        """
        self.tools: Dict[str, Any] = {}

    def registerTool(self, name: str, descriptoin: str, tool: callable):
        """登记工具名称、用途和实际执行的函数。

        ReAct 的命令行入口用它注册搜索函数，应用也可注册自己的函数。
        重复注册同名工具时覆盖旧条目。

        Args:
            name: 对应 ReAct 动作方括号前的工具名。
            descriptoin: 工具用途说明，参数名沿用当前实现。
            tool: 接受一段动作参数的可调用对象。

        Examples:
            在已有的 executor 中注册一个回显函数。

                executor.registerTool("Echo", "回显输入", lambda text: text)
                assert "Echo" in executor.getAvailableTools()
        """
        if name in self.tools:
            print(f"警告：工具 {name} 已经存在，将被覆盖")

        self.tools[name] = {"description": descriptoin, "tool": tool}
        print(f"工具 {name} 注册成功")

    def getTool(self, name: str) -> callable:
        """按名字查找 ReAct 要执行的工具函数。

        ReActAgent.run() 解析出工具名后用它查找函数，再传入动作参数。

        Args:
            name: 解析出来的工具名称。

        Returns:
            工具函数。找不到对应工具时打印提示并返回 None。

        Examples:
            假设 Echo 已登记为回显函数。

                echo = executor.getTool("Echo")
                assert echo("你好") == "你好"
        """
        tool = self.tools.get(name, {}).get("tool")
        if not tool:
            print(f"警告：工具 {name} 不存在")
            return None
        return tool

    def getAvailableTools(self) -> str:
        """列出 ReAct 可以选择的工具名。

        ReActAgent.run() 在每步组装提示词时调用它，把工具名放入可用工具部分。

        Returns:
            由工具名组成的列表，顺序与注册顺序一致。

        Examples:
            >>> executor = ToolExecutor()
            >>> executor.registerTool("Echo", "回显输入", lambda text: text)
            工具 Echo 注册成功
            >>> executor.getAvailableTools()
            ['Echo']
        """
        return list(self.tools.keys())

if __name__ == "__main__":

    executor = ToolExecutor()
    import search
    executor.registerTool(name = "search",
                          descriptoin = "一个网页搜索引擎。当你需要回答关于时事、事实以及在你的知识库中找不到的信息时，应使用此工具",
                          tool = search.search)
    print("可用的tools:")
    print(executor.getAvailableTools())

    print("尝试使用工具")
    query = input("请输入查询：")
    tool = executor.getTool(name = "search")
    result = tool(query)
    print(f"工具返回结果：")
    print(result)
