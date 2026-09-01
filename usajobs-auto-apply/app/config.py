from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    usajobs_api_key: str = ""
    usajobs_user_agent: str = ""
    anthropic_api_key: str = ""
    search_interval_hours: float = 6.0
    database_url: str = "sqlite:///./usajobs_auto_apply.db"


settings = Settings()
