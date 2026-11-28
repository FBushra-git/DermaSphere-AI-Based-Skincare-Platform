from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    mysql_url: str
    jwt_secret: str = "local-development-secret-change-before-deployment"
    jwt_expire_minutes: int = 60
    frontend_origins: str = "http://localhost:3000"
    frontend_url: str = "http://localhost:3000"
    backend_url: str = "http://localhost:8000"
    sslcommerz_store_id: str | None = None
    sslcommerz_store_password: str | None = None
    sslcommerz_is_sandbox: bool = True

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @property
    def allowed_origins(self) -> list[str]:
        return [
            origin.strip()
            for origin in self.frontend_origins.split(",")
            if origin.strip()
        ]


settings = Settings()
