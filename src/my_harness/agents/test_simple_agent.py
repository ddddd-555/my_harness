from dotenv import load_dotenv
from .simple import MySimpleAgent
from ..llm.openai_compatible import MYLLM
from ..tools.registry import ToolRegistry
from ..tools.calculator import CalculatorTool

if __name__ == "__main__":
    load_dotenv()
    llm = MYLLM()

    print("========测试1：基础会话========")
    agent = MySimpleAgent(
        name = "基础会话测试agent",
        llm = llm,
        system_prompt = "请简洁回答。"
    )
    input_text = "提出一道四则运算计算题，不要太过于简单，以字符串形式返回"
    replay1 = agent.run(input_text)

    print("\n\n"+"="*10 + "本次agent对话历史" + "="*10)
    agent.display_history()





    print("========测试2：工具调用========")
    tool_registry = ToolRegistry()
    tool_registry.register_tool(CalculatorTool())

    tooled_agent = MySimpleAgent(
        name = "工具调用测试agent",
        llm = llm,
        system_prompt = "你可以使用工具，请简洁回答。",
        tool_registry = tool_registry,
        enable_tool = True,
    )
    replay2 = tooled_agent.run(input_text = f"计算以下计算题:{replay1}")
    print("\n\n"+"="*10 + "本次agent对话历史" + "="*10)
    tooled_agent.display_history()




    print("========测试3：流式输出========")

    streamed_agent = MySimpleAgent(
        name = "流式输出测试agent",
        llm = llm,
        system_prompt = "请详细回答。",
    )
    input_text = "请给我讲一个有趣的历史"
    for _ in streamed_agent.run_stream_return(input_text = input_text):
        pass

    print("\n\n"+"="*10 + "本次agent对话历史" + "="*10)
    streamed_agent.display_history()
