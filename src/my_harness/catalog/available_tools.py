"""管理当前框架中可用的工具"""

from ..tools.tool_base import Tool
from ..tools.calculator import CalculatorTool
from ..tools.search import SearchTool

AVAILABLE_TOOLS: dict[str, type[Tool]] = {
    "my_calculator": CalculatorTool,
    "tavily_search": SearchTool,
}