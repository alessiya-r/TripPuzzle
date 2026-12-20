from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file="../.env", extra="ignore")

    database_url: str
    ors_api_key: str = ""  # пусто — считаем время пути по прямой
    ors_base_url: str = "https://api.openrouteservice.org"


settings = Settings()
