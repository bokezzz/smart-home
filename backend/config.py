"""全局配置模块：统一从环境变量读取，禁止硬编码密钥。"""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Smart Home Backend"
    database_url: str = "sqlite:///./smart_home.db"
    seed_mode: str = "none"  # none | demo | empty
    device_adapter: str = "mock"  # mock | http_simulator
    simulator_base_url: str = "http://localhost:8001"
    auth_secret: str = "dev-only-change-in-env"
    auth_token_ttl_minutes: int = 480
    internal_api_token: str = "dev-internal-token"
    require_auth: bool = True
    default_home_username: str = "home"
    default_home_password: str = "home123"
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]
    command_timeout_seconds: float = 3.0
    command_max_retries: int = 1
    command_lock_wait_seconds: float = 1.0
    heartbeat_offline_timeout_seconds: int = 30
    heartbeat_watch_interval_seconds: float = 10.0
    manual_override_minutes: int = 30
    default_max_total_power_w: float = 8000.0
    default_high_power_threshold_w: float = 1000.0
    default_max_concurrent_high_power: int = 2
    default_stagger_interval_ms: int = 3000

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")


settings = Settings()
