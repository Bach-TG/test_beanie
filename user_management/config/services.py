from pydantic import BaseModel

from config import root_config


class ServicesConfig(BaseModel):
    TEMPO_URL: str = root_config.services.tempo.url
    TEMPO_API_KEY: str | None = root_config.services.tempo.api_key
