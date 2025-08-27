from typing import Any

from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase

from config.settings import mongo_config


class Client:
    root: AsyncIOMotorClient[Any] = AsyncIOMotorClient(
        mongo_config.LINK, uuidRepresentation="standard"
    )
    database: AsyncIOMotorDatabase[Any] = root[mongo_config.DATABASE]

    def get_root(self) -> AsyncIOMotorClient[Any]:
        return self.root

    def get_database(self) -> AsyncIOMotorDatabase[Any]:
        return self.database

    async def close(self) -> None:
        self.root.close()
