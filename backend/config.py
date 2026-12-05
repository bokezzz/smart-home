"""全局配置模块：统一从环境变量读取，禁止硬编码密钥。"""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Smart Home Backend"
    database_url: str = "sqlite:///./smart_home.db"
    device_adapter: str = "mock"  # mock | http_simulator
    simulator_base_url: str = "http://localhost:8001"
    auth_secret: str = "dev-only-change-in-env"
    manual_override_minutes: int = 30
    default_max_total_power_w: float = 8000.0
    default_high_power_threshold_w: float = 1000.0
    default_max_concurrent_high_power: int = 2
    default_stagger_interval_ms: int = 3000

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")


settings = Settings()
