from config.app import AppConfig
from config.auth import AuthConfig
from config.db_config import MongoConfig
from config.services import ServicesConfig

mongo_config = MongoConfig()
auth_config = AuthConfig()
service_config = ServicesConfig()
app_config = AppConfig()


class Configs:
    @staticmethod
    def get_mongo_config() -> MongoConfig:
        return mongo_config

    @staticmethod
    def get_auth_config() -> AuthConfig:
        return auth_config
