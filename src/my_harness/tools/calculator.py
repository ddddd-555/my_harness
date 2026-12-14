import ast
import operator
import math
from typing import Dict, Any

from .registry import ToolRegistry, Tool
from .tool_base import ToolParam

def calculator(expression: str) -> str:
    """解析并计算一个数学表达式，返回结果文本。

    create_calculator_registry() 把此函数登记为 my_calculator。
    ToolRegistry.execute_tool() 随后把 Agent 或示例传入的表达式交给它。

    Args:
        expression: 算式文本，例如 "2 + 3" 或 "sqrt(16)"。

    Returns:
        求值结果的字符串表示。空表达式和求值异常会返回对应的错误提示。
        若 _eval_node() 未得到结果，则返回 "None"。

    Examples:
        >>> calculator("2 + 3")
        '5'
        >>> calculator("sqrt(16)")
        '4.0'
    """
    if not expression.strip():
        return "计算表达式不能为空"

    operators = {
        ast.Add: operator.add,
        ast.Sub: operator.sub,
        ast.Mult: operator.mul,
        ast.Div: operator.truediv,
        ast.Pow: operator.pow,
        ast.BitXor: operator.xor,
        ast.USub: operator.neg,
        ast.UAdd: operator.pos,
        ast.FloorDiv: operator.floordiv,
        ast.Mod: operator.mod,
        ast.Invert: operator.invert,
    }

    functions = {
        'sqrt': math.sqrt,
        'pi': math.pi,
        'e': math.e,
        'sin': math.sin,
        'cos': math.cos,
        'tan': math.tan,
        'asin': math.asin,
        'acos': math.acos,
        'atan': math.atan,
        'log': math.log,
    }

    try:
        node = ast.parse(expression, mode='eval')
        result = _eval_node(node.body, operators, functions)
        return str(result)
    except:
        return "计算失败，请检查表达式格式"

def _eval_node(node, operators, functions):
    """根据节点类型递归计算表达式语法树。

    calculator() 解析表达式后使用它求值。二元计算或函数调用也会递归
    调用此方法，先得到子表达式的值，再执行已登记的运算符或函数。

    Args:
        node (ast.AST): 当前要计算的语法树节点。
        operators (dict): AST 运算符类型到对应 Python 函数的映射。
        functions (dict): 可调用数学函数及常量的名称映射。

    Returns:
        整个节点的求值结果，例如整数或浮点数。未处理的节点可能返回 None。

    Examples:
        >>> node = ast.parse("2 + 3", mode="eval").body
        >>> _eval_node(node, {ast.Add: operator.add}, {})
        5
    """
    if isinstance(node, ast.Constant):
        return node.value
    elif isinstance(node, ast.BinOp):
        left = _eval_node(node.left, operators, functions)
        right = _eval_node(node.right, operators, functions)
        op = operators.get(type(node.op))
        return op(left, right)
    elif isinstance(node, ast.Call):
        func_name = node.func.id
        if func_name in functions:
            args = [_eval_node(arg, operators, functions) for arg in node.args]
            return functions[func_name](*args)
    elif isinstance(node, ast.Name):
        if node.id in functions:
            return functions[node.id]

def create_calculator_registry():
    """创建注册了 my_calculator 的工具注册表。

    test_calculator_tool() 用它准备能够直接执行算式的注册表。
    应用也可以把这份注册表传给需要计算器的对话 Agent。

    Returns:
        已将 CalculatorTool 注册为 my_calculator 的 ToolRegistry 实例。

    Examples:
        创建注册表并计算表达式。

            registry = create_calculator_registry()
            assert registry.execute_tool("my_calculator", "2 + 3") == "5"
    """
    registry = ToolRegistry()

    registry.register_tool(CalculatorTool())
    return registry

class CalculatorTool(Tool):
    """简单的数学计算工具，支持基本运算(+,-,*,/)和sqrt函数。"""
    def __init__(self):
        super().__init__(
            name = "my_calculator",
            description = "简单的数学计算工具，支持基本运算(+,-,*,/)和sqrt函数",
        )
        self.calculator = calculator
    def run(self, params: Dict[str, Any]) -> str:
        """
        Args:
            params: 计算器工具接受的参数字典，包含以下字段:
                - expression(str): 必填, 要计算的数学表达式，例如 '2 + 3' 或 'sqrt(16)'。
        """
        return self.calculator(params["expression"])

    def get_params(self):
        return [
            ToolParam(
                name = "expression",
                type = "string",
                description = "要计算的数学表达式，例如 '2 + 3' 或 'sqrt(16)'",
                required = True,

            )
        ]
