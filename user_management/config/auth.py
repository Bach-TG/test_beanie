from pydantic import BaseModel

from config import root_config


class AuthConfig(BaseModel):
    JWT_PRIVATE_ALGORITHM: str = root_config.authentication.jwt_private.algorithm
    JWT_PRIVATE_SECRET_KEY: str = root_config.authentication.jwt_private.secret_key
    JWT_PRIVATE_EXPIRES_MINUTES: int = (
        root_config.authentication.jwt_private.expire_minutes
    )
    JWT_PUBLIC_ALGORITHM: str = root_config.authentication.jwt_public.algorithm
    JWT_PUBLIC_SECRET_KEY: str = root_config.authentication.jwt_public.secret_key
    JWT_PUBLIC_EXPIRES_MINUTES: int = (
        root_config.authentication.jwt_public.expire_minutes
    )
    API_KEY_NAME: str = root_config.authentication.api_key.name
    API_KEY_VALUE: str = root_config.authentication.api_key.value
    ALLOWED_IPS: list[str] | None = root_config.authentication.cors.allow_ips
    ALLOW_ORIGINS: list[str] | None = root_config.authentication.cors.allow_origins
    ALLOW_ORIGINS_REGEX: str | None = (
        root_config.authentication.cors.allow_origins_regex
    )
