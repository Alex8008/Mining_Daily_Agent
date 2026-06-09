from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    deepseek_api_key: str = ""
    deepseek_base_url: str = "https://api.deepseek.com"
    deepseek_model: str = "deepseek-chat"

    mcp_news_url: str = "http://mining-news-mcp:8101/mcp"
    mcp_pdf_url: str = "http://mineral-pdf-mcp:8102/mcp"
    mcp_price_url: str = "http://lme-price-mcp:8103/mcp"

    agent_host: str = "0.0.0.0"
    agent_port: int = 8000

    log_level: str = "INFO"


settings = Settings()
