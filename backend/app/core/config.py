from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file="../.env", extra="ignore")

    db_host: str = "localhost"
    db_port: int = 5432
    db_name: str = "sova_hub"
    db_user: str = "sova_hub"
    db_password: str = ""
    database_url: str | None = None
    sova_frontend_port: int = 5173
    sova_backend_port: int = 8000
    sova_admin_email: str = ""
    sova_admin_password: str = ""
    sova_admin_first_name: str = "Sova"
    sova_admin_last_name: str = "Admin"

    @property
    def sqlalchemy_url(self) -> str | URL:
        return self.database_url or URL.create(
            "postgresql+psycopg",
            username=self.db_user,
            password=self.db_password,
            host=self.db_host,
            port=self.db_port,
            database=self.db_name,
        )

    @property
    def allowed_origins(self) -> list[str]:
        return [
            f"http://{host}:{port}"
            for host in ("localhost", "127.0.0.1")
            for port in (self.sova_frontend_port, self.sova_backend_port)
        ]


settings = Settings()
