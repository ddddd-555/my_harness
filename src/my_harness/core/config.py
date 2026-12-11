"""管理 my_harness 的默认配置和环境变量。"""
import os
from typing import Optional, Dict, Any
from pydantic import BaseModel

class Config(BaseModel):
    """集中保存框架的模型参数和运行设置。

    Agent.__init__() 在调用方省略配置时创建默认实例。应用也可以自行
    创建 Config 后传给 Agent。

    Attributes:
        default_model: 框架配置中的默认模型标识。
        default_provider: 框架配置中的默认提供商名称。
        temperatre: 模型的采样温度，字段名沿用当前实现的拼写。
        max_tokens: 配置中记录的输出 token 上限，可为 None。
        debug: 是否启用调试的配置项。
        log_level: 日志级别字符串。
        max_history_length: 配置中记录的历史长度上限。

    Examples:
        自定义配置并传给已配置模型的 Agent。

            settings = Config(debug=True, log_level="DEBUG")
            agent = MysimpleAgent("助手", llm, config=settings)
    """

    #LLM配置
    default_model: str = "deepseek-v4-flash"
    default_provider: str = "deepseek"
    temperatre: float = 0.7
    max_tokens: Optional[int] = None

    #系统配置
    debug: bool = False
    log_level: str = "INFO"

    #其他配置
    max_history_length: int = 100

    @classmethod
    def from_env(cls) -> "Config":
        """根据进程环境变量创建配置实例。

        应用在启动时调用它读取 DEBUG、LOG_LEVEL、TEMPERATURE 和
        MAX_TOKENS。如果配置放在 .env 中，入口需先加载该文件。

        Returns:
            包含读取结果的 Config 实例。其余字段使用类定义中的默认值。

        Raises:
            ValueError: TEMPERATURE 或非空的 MAX_TOKENS 无法转成数字。

        Examples:
            假设环境中已设置 TEMPERATURE=0.3。

                settings = Config.from_env()
                assert settings.temperatre == 0.3
        """
        return cls(
            debug = os.getenv("DEBUG", "false").lower() == "true",
            log_level = os.getenv("LOG_LEVEL", "INFO"),
            temperatre = float(os.getenv("TEMPERATURE", "0.7")),
            max_tokens = int(os.getenv("MAX_TOKENS")) if os.getenv("MAX_TOKENS") else None,
        )

    def to_dict(self) -> Dict[str, Any]:
        """把当前配置转换为字典，供应用查看或序列化。

        Returns:
            包含全部配置字段名和当前值的字典。

        Examples:
            >>> Config(log_level="DEBUG").to_dict()["log_level"]
            'DEBUG'
        """
        return self.model_dump()
