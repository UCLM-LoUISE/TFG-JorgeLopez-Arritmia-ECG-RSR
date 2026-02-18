from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    APP_NAME: str = "ECG-Arritmia API"
    APP_VERSION: str = "0.1.0"
    DATA_DIR: str = "/data"
    API_HOST: str = "0.0.0.0"
    API_PORT: int = 8000
    LOG_LEVEL: str = "info"

    class Config:
        env_file = ".env"
        case_sensitive = True


settings = Settings()