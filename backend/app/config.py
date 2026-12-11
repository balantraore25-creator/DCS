from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    mongo_uri: str = "mongodb://localhost:27017/?replicaSet=rs0"
    mongo_db: str = "dcs"
    redis_url: str = "redis://localhost:6379/0"
    sabre_mock: bool = True
    sabre_base_url: str = "https://api.cert.platform.sabre.com"
    sabre_token: str = ""
    lock_ttl_seconds: int = 60

    model_config = {"env_file": ".env", "extra": "ignore"}


settings = Settings()
