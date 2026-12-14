import os
from tavily import TavilyClient
from dotenv import load_dotenv
from typing import Any, Dict, Iterable, List, Optional

from .tool_base import Tool, ToolParam

load_dotenv()

def search(query: str) -> str:
    """通过 Tavily 搜索网页并返回结果文本。

    ReAct 的命令行入口先把此函数注册到 ToolExecutor。模型请求搜索时，
    ReActAgent.run() 用动作中的关键词调用它，再把结果写入任务轨迹。

    Args:
        query: 要搜索的关键词或问题。

    Returns:
        Tavily 生成的答案。没有答案时返回最多前三条结果的标题和摘要。
        未配置密钥、没有搜索结果或请求异常时返回相应的提示文本。

    Examples:
        配置 TAVILY_API_KEY 后，可以直接搜索一组关键词。

            result = search("Python 列表推导式 示例")
            print(result)  # 文本内容取决于搜索服务返回的数据
    """

    print(f"正在执行[Tavily]网页搜索：{query}")

    try:
        apiKey = os.getenv("TAVILY_API_KEY")
        if not apiKey:
            return (f"错误: TAVILY_API_KEY未在.env中配置")
        
        client = TavilyClient(api_key=apiKey)

        response = client.search(
            query = query,
            search_depth = "basic",
            max_results = 5,
            include_answer = True,
            include_raw_content = False,
        )

        # 1. 如果有自动生成的答案，直接返回
        if response.get("answer"):
            return response["answer"]
        
        # 2. 否则从搜索结果中提取摘要
        results = response.get("results",[])
        if results:
            snippets = []
            for i, res in enumerate(results[:3]):
                title = res.get("title", "")
                content = res.get("content", "")
                # 截取前 200 字符作为摘要，避免过长
                snippet = content[:200] + ("..." if len(content) > 200 else "")
                snippets.append(f"[{i+1}] {title}\n{snippet}")
            return ("\n\n".join(snippets))
        return (f"没找到 '{query}' 相关的信息")

    except Exception as e:
        return (f"搜索时发生错误:{e}")

class SearchTool(Tool):
    def __init__(self):
        """
        初始化搜索工具类
        继承自Tool基类，设置工具名称和描述
        """
        super().__init__(name = "tavily_search",
                         description = "通过 Tavily 搜索网页的工具类",)
        self.search = search  
    def run(self, params: Dict[str, Any]) -> str:
        """
        Args:
            params: 搜索工具接受的参数字典，包含以下字段:
                - query(str): 必填, 要搜索的关键词或问题
        """
        return self.search(query = params["query"])

    def get_params(self):
        search_tool_params = [
            ToolParam(
                name = "query",
                type = "string",
                description = "要搜索的关键词或问题",
                required = True,
            )
        ]

        return search_tool_params