import os
from pathlib import Path
from openai import OpenAI
from dotenv import load_dotenv
from typing import List, Dict, Iterator

class MYLLM:
    """用 OpenAI SDK 请求兼容 Chat Completions 的模型服务。

    应用先创建模型客户端，再将其传给 MysimpleAgent、ReActAgent、
    Plan_SolveAgent 或 ReflectionAgent。

    Attributes:
        model: 发送给模型服务的模型标识。
        client: 负责发送请求的 OpenAI SDK 客户端。

    Examples:
        在启动入口加载模型配置后创建客户端，再传给 Agent。

            llm = MYLLM()
            agent = ReflectionAgent(llm)
    """
    def __init__(self, model: str = None, apikey: str = None, baseurl: str = None, timeout: int = None):
        """读取模型配置并创建 SDK 客户端。

        应用启动入口和各 Agent 的命令行示例在创建 Agent 实例前调用它。

        Args:
            model: 模型标识，省略时读取 LLM_MODEL_ID。
            apikey: 服务密钥，省略时读取 LLM_API_KEY。
            baseurl: 服务地址，省略时读取 LLM_BASE_URL。
            timeout: 请求超时秒数，省略时读取 LLM_TIMEOUT，默认 60 秒。

        Raises:
            ValueError: 模型标识、密钥或地址缺失，或环境变量中的超时无法转成整数。

        Examples:
            在启动入口加载环境变量后，仅覆盖超时时间。

                llm = MYLLM(timeout=30)
        """
        self.model = model or os.getenv("LLM_MODEL_ID")
        apikey = apikey or os.getenv("LLM_API_KEY")
        baseurl = baseurl or os.getenv("LLM_BASE_URL")

        required = {
            "LLM_MODEL_ID": self.model,
            "LLM_API_KEY": apikey,
            "LLM_BASE_URL": baseurl,
        }
        missing = [name for name, value in required.items() if not value or not value.strip()]
        if missing:
            raise ValueError(f"缺少模型配置：{', '.join(missing)}")

        if timeout is None:
            timeout = int(os.getenv("LLM_TIMEOUT") or "60")
        self.client = OpenAI(api_key=apikey, base_url=baseurl, timeout=timeout)

    def think(self,
              messages: List[Dict[str,str]],
              temperature: float = 0,
              #stream_: bool = False,
              **kwargs, ) -> str:
        """调用模型并收齐整段文本。

        MysimpleAgent、ReActAgent、Planner、Executor 和 ReflectionAgent
        用完整回复进行对话、动作解析、规划执行或代码反思。本方法在内部
        读取流式事件，收齐后一次性返回给调用方。

        Args:
            messages: 模型请求的消息列表，每条消息含 role 和 content。
            temperature: 采样温度，默认为 0。
            **kwargs: 转交给 SDK 的其他请求参数，例如 max_tokens。
                model 和 stream 在此方法中指定。

        Returns:
            拼接后的回复文本。请求或读取响应时发生异常会记录错误并返回 None。

        Examples:
            对已配置的客户端发起一次请求，等待完整回复。

                messages = [{"role": "user", "content": "请打个招呼。"}]
                reply = llm.think(messages, temperature=0.2)
        """
        print(f"正在调用{self.model}模型...")

        try:
            respoense = self.client.chat.completions.create(
                model = self.model,
                messages=messages,
                temperature=temperature,
                stream = True,
                **kwargs,
            )

            print(f"模型响应成功")
            collected_content = []
            for chunk in respoense:
                if not chunk.choices:
                    continue
                content = chunk.choices[0].delta.content or ""
                # ReAct 会打印解析后的内容，调试模型原文时可恢复这行及下面的换行。
                # print(content, end="", flush = True)
                collected_content.append(content)
            # print()  #在流式输出后换行
            return "".join(collected_content)
        except Exception as e:
            print(f"模型响应失败: {e}")
            return None

    def think_stream_return(self,
              messages: List[Dict[str,str]],
              temperature: float = 0,
              **kwargs, ) -> Iterator[str]:
        """逐段产出模型回复。

        MysimpleAgent.stream_run() 消费这个生成器，把片段继续交给显示端。
        第一次迭代时发起模型请求，请求或读取流时的异常交给调用方处理。

        Args:
            messages: 模型请求的消息列表，每条消息含 role 和 content。
            temperature: 采样温度，默认为 0。
            **kwargs: 转交给 SDK 的其他请求参数，例如 max_tokens。
                model 和 stream 在此方法中指定。

        Yields:
            某个响应块的文本增量。有候选项但无正文的块会产出空字符串。

        Examples:
            在已配置的客户端上逐段打印回复。

                messages = [{"role": "user", "content": "请打个招呼。"}]
                for text in llm.think_stream_return(messages):
                    print(text, end="", flush=True)
        """
        print(f"正在调用{self.model}模型...")

        respoense = self.client.chat.completions.create(
            model = self.model,
            messages=messages,
            temperature=temperature,
            stream = True,
            **kwargs,
        )

        print(f"模型响应成功")
        #collected_content = []
        for chunk in respoense:
            if not chunk.choices:
                continue
            content = chunk.choices[0].delta.content or ""
            # ReAct 会打印解析后的内容，调试模型原文时可恢复这行及下面的换行。
            # print(content, end="", flush = True)
            yield content


if __name__ == "__main__":
    project_root = Path(__file__).resolve().parents[3]
    load_dotenv(project_root / ".env")

    try:
        llm = MYLLM()

        query = input("请输入你的问题：")
        example_messages = [
            {"role": "system", "content": "你是一个python专家，负责回答用户提出的python相关问题"},
            {"role": "user", "content": query}
        ]

        print(f"调用llm中")
        responseText = llm.think(example_messages)
        if responseText:
            print("得到模型响应")
            print(responseText)

    except ValueError as e:
        print(e)
