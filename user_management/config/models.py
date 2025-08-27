from pydantic import BaseModel


# --------------------------------
# AUTHENTICATION
# --------------------------------
class CORSConfig(BaseModel):
    allow_ips: list[str] | None
    allow_origins: list[str] | None
    allow_origins_regex: str | None


class JWTConfig(BaseModel):
    algorithm: str
    secret_key: str
    expire_minutes: int


class APIKeyConfig(BaseModel):
    name: str
    value: str


class AuthConfig(BaseModel):
    cors: CORSConfig
    jwt_private: JWTConfig
    jwt_public: JWTConfig
    api_key: APIKeyConfig


# --------------------------------
# DATABASE
# --------------------------------
class MongoConfig(BaseModel):
    host: str
    internal_port: int
    external_port: int
    username: str
    password: str
    database: str


class DatabaseConfig(BaseModel):
    mongo: MongoConfig


# --------------------------------
# SERVICE
# --------------------------------
class ServiceBase(BaseModel):
    url: str
    api_key: str | None


class TempoConfig(ServiceBase): ...


class ServiceConfig(BaseModel):
    tempo: TempoConfig


# --------------------------------
# APP
# --------------------------------
class AppConfig(BaseModel):
    name: str
    title: str
    description: str
    observability: bool
    proxy_root_path: str
    uvicorn_logging_format: str


# --------------------------------
# ROOT CONFIG
# --------------------------------
class RootConfig(BaseModel):
    authentication: AuthConfig
    app: AppConfig
    database: DatabaseConfig
    services: ServiceConfig
