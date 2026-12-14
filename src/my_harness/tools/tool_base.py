from abc import ABC, abstractmethod
from typing import Dict, Any, List, Literal
from pydantic import BaseModel

class ToolParam(BaseModel):
    """描述一个工具参数的类型、含义和可选性。

    具体工具的 get_params() 返回这类对象，Tool.to_openai_schema()
    再用它们生成 API 所用的参数声明。

    Attributes:
        name: 参数名，例如 "query"。
        type: Schema 类型，例如 "string"、"integer" 或 "array"。
        description: 向模型解释该值的填写方式。
        required: 是否必须提供此参数，默认 True。
        default: 附加的默认值信息，注册表为缺省的可选参数填入非 None 的默认值。

    Examples:
        >>> param = ToolParam(name="query", type="string", description="搜索关键词")
        >>> param.name, param.type, param.required
        ('query', 'string', True)
    """
    name: str
    description: str
    type: Literal["string", "integer", "array", "boolean", "object", "number", "null"]
    required: bool = True
    default: Any = None

class Tool(ABC):
    """约定可注册的工具对象怎样执行和声明输入。

    工具开发者通过子类实现 run() 和 get_params()。注册表负责保存实例，
    Agent 再根据模型回复里的工具名调用相应实例。

    Attributes:
        name: 供注册表查找和模型选择的工具名称。
        description: 用于提示词或工具声明的功能描述。

    Examples:
        假设 echo_tool 是实现了两个抽象方法的工具实例。

            registry = ToolRegistry()
            registry.register_tool(echo_tool)
            result = registry.execute_tool(echo_tool.name, {"input": "你好"})
    """

    def __init__(self, name: str, description: str):
        """保存工具名称和用途说明。

        具体工具的构造函数通过 super().__init__() 设置这两个公共字段，
        ToolRegistry 用名称注册工具，用说明生成工具清单。

        Args:
            name: 工具注册名。
            description: 给调用方和模型看的工具用途说明。

        Examples:
            在具体工具的构造函数中初始化基类。

                super().__init__(name="echo", description="返回输入文本")
        """
        self.name = name
        self.description = description

    @abstractmethod
    def run(self, params: Dict[str, Any]) -> str:
        """定义执行一次工具调用的抽象接口。

        MysimpleAgent._execute_tool_call() 和 ToolRegistry.execute_tool()
        会调用具体子类的实现来执行请求。

        Args:
            params: 工具参数字典，具体字段由该工具的 get_params() 说明。

        Returns:
            工具执行结果的文本表示，供调用方读取或回传给模型。

        Examples:
            假设 echo_tool 的 run() 原样返回 input 字段。

                assert echo_tool.run({"input": "你好"}) == "你好"
        """
        pass

    @abstractmethod
    def get_params(self) -> List[ToolParam]:
        """声明具体工具接收的参数。

        Tool.to_openai_schema() 调用它取得参数元数据，生成模型可读的声明。

        Returns:
            ToolParam 列表，每项描述一个参数。

        Examples:
            只有一个必填输入的回显工具，可以在重写此方法时返回以下列表。

                return [ToolParam(name="input", type="string", description="要回显的文字")]
        """
        pass

    def to_openai_schema(self) -> dict[str, Any]:
        """生成当前工具的 Chat Completions 函数声明。

        接入原生 Function Calling 的代码可在组装请求时调用此方法，
        将生成的字典放入 SDK 的 tools 列表。

        Returns:
            带有名称、描述和 JSON Schema 参数说明的函数字典。非 None 的默认值
            会写进参数描述。数组元素类型目前统一写为 "string"。

        Examples:
            假设 echo_tool 只声明了一个必填的字符串参数 input。

                schema = echo_tool.to_openai_schema()
                assert schema["type"] == "function"
                parameters = schema["function"]["parameters"]
                assert parameters["properties"]["input"]["type"] == "string"
                assert parameters["required"] == ["input"]
        """
        params = self.get_params()

        #构建properties
        properties = {}
        required = []

        for param in params:
            #基础属性定义
            prop = {
                "type": param.type,
                "description": param.description,
            }

            #如果参数有默认值，则添加默认值(OpenAI Schema 不支持默认值)
            if param.default is not None:
                prop["description"] = f"{param.description} (默认值: {param.default})"

            #如果是数组类型，添加items定义
            if param.type == "array":
                prop["items"] = {"type": "string"}

            properties[param.name] = prop

            #收集必须参数            
            if param.required:
                required.append(param.name)

        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": {
                    "type": "object",
                    "properties": properties,
                    "required": required
                }
            }
        }
