from dotenv import load_dotenv

from .calculator import create_calculator_registry

load_dotenv()

def test_calculator_tool():
    """运行几组计算器用例并打印结果。

    模块作为脚本运行时会调用它，用来核对 my_calculator 的注册、查找
    和执行。函数依次执行测试算式，结果通过终端输出供人工检查。

    Examples:
        在项目的 src 目录下运行模块。算式 2+3 会打印结果 5。

            python -m my_harness.tools.test_my_calculator
    """

    # 创建计算器注册表
    registry = create_calculator_registry()

    print("测试计算器工具")

    test_cases = [
        "2+3",
        "2-3",
        "2*3",
        "2/3",
        "2**3",  # Python 中 ** 表示乘方，^ 表示按位异或
    ]

    for i, expression in enumerate(test_cases):
        print(f"测试用例{i+1}: {expression}")
        res = registry.execute_tool("my_calculator", expression)
        print(f"结果: {res}")

if __name__ == "__main__":
    test_calculator_tool()
