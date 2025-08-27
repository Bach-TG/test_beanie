import logging
from functools import wraps
from typing import Any

from config.db_config import MongoCollection
from config.settings import Configs
from hooks.error import ResourceDuplication, ResourceNotFound
from motor.core import AgnosticCollection as AsyncCollection
from motor.core import AgnosticCursor
from motor.motor_asyncio import AsyncIOMotorClient
from pydantic import BaseModel, Field, model_validator
from pymongo import MongoClient
from pymongo.collection import Collection as SyncCollection
from pymongo.collection import CommandCursor, UpdateResult
from pymongo.errors import DuplicateKeyError, PyMongoError
from pymongo.results import InsertOneResult
from typing_extensions import Self

logger = logging.getLogger(__name__)
mongo_configs = Configs.get_mongo_config()


# pyright:  reportUnknownParameterType=false, reportMissingParameterType=false, reportUnknownArgumentType=false, reportUnknownMemberType=false, reportUnknownVariableType=false
# TODO: Refactor to solve the type checking later
def async_ensure_db_collection_exists(func):
    """
    Async Decorator to check if the database and collection exist before executing the function.
    Raises an error if either is missing.
    """

    @wraps(func)
    async def wrapper(self, database: str, collection: str, *args, **kwargs):
        # Check if the database exists
        if database not in await self.async_driver.list_database_names():
            raise ValueError(f"Database '{database}' does not exist.")

        # Check if the collection exists in the database
        db = self.async_driver[database]
        if collection not in await db.list_collection_names():
            raise ValueError(
                f"Collection '{collection}' does not exist in database '{database}'."
            )

        # Proceed with the original function
        return await func(self, database, collection, *args, **kwargs)

    return wrapper


def sync_ensure_db_collection_exists(func):
    """
    Decorator to check if the database and collection exist before executing the function.
    Raises an error if either is missing.
    """

    @wraps(func)
    def wrapper(self, database: str, collection: str, *args, **kwargs):
        # Check if the database exists
        if database not in self.sync_driver.list_database_names():
            raise ResourceNotFound(f"Database '{database}' does not exist.")

        # Check if the collection exists within the database
        db = self.sync_driver[database]
        if collection not in db.list_collection_names():
            raise ResourceNotFound(
                f"Collection '{collection}' does not exist in database '{database}'."
            )

        # Proceed with the function if checks pass
        return func(self, database, collection, *args, **kwargs)

    return wrapper


class MongoDriver(BaseModel):
    host: str
    sync_driver: MongoClient[dict[str, Any]] = Field(default=None, init=False)
    async_driver: AsyncIOMotorClient[dict[str, Any]] = Field(default=None, init=False)

    class Config:
        arbitrary_types_allowed: bool = True

    @model_validator(mode="after")
    def create_driver(self) -> Self:
        self.sync_driver = MongoClient(self.host)
        self.async_driver = AsyncIOMotorClient(self.host)
        return self

    def recreate_indexes(self, database: str, collection: MongoCollection) -> None:
        """
        Drops all existing indexes except the default `_id` index and recreates
        """
        if database not in self.sync_driver.list_database_names():
            raise ValueError(f"Database '{database}' does not exist.")

        collection_driver: SyncCollection[dict[str, Any]] = self.sync_driver[database][
            collection.name
        ]
        existing_indexes = collection_driver.index_information()

        logger.info(f"Deleting existing indexes: {existing_indexes}")

        # Drop all indexes except the default `_id` index
        for index in existing_indexes:
            if index != "_id_":
                collection_driver.drop_index(index)

        # Create new indexes
        for _field in collection.fields_to_index:
            collection_driver.create_index(
                _field,
                unique=True,
                partialFilterExpression={
                    _field: {"$type": "string"},
                },
            ) if _field in collection.fields_to_unique else collection_driver.create_index(
                _field
            )

        logger.info(
            f"Successfully recreated indexes for collection {collection.name} of database {database}"
        )

    def initialize_collections(
        self,
        database: str,
        collections: list[MongoCollection] = mongo_configs.LIST_COLLECTIONS,
    ) -> None:
        """
        Check if the database and collection do not exist, then create and index them.
        """
        if database not in self.sync_driver.list_database_names():
            database_driver = self.sync_driver[database]

            for collection in collections:
                collection_driver: SyncCollection[dict[str, Any]] = database_driver[
                    collection.name
                ]
                # Create indexes for the fields in the collection
                for _field in collection.fields_to_index:
                    collection_driver.create_index(
                        _field,
                        unique=True,
                        partialFilterExpression={
                            _field: {"$type": "string"},
                        },
                    ) if _field in collection.fields_to_unique else collection_driver.create_index(
                        _field
                    )
                # Notify the collection is created with the details of index
                logger.info(
                    (
                        f"Successfully created the collection {collection.name}\n"
                        f"with the index: {collection_driver.index_information()}"
                    )
                )
            logger.info(f"Successfully created the database {database}")
            return None
        else:
            logger.info(f"The database {database} already exists!")
            return

    # ====================
    # Document Operations
    # ====================
    @sync_ensure_db_collection_exists
    def insert_one(
        self, database: str, collection: str, document: dict[str, Any]
    ) -> dict[str, Any]:
        """
        Insert a single document
        """
        collection_driver: SyncCollection[dict[str, Any]] = self.sync_driver[database][
            collection
        ]
        try:
            result: InsertOneResult = collection_driver.insert_one(document)

            logger.info(
                (
                    f"Successfully inserted a document: {document}"
                    f"into the collection {collection} of the database {database}"
                )
            )
            inserted_document: dict[str, Any] | None = collection_driver.find_one(
                {"_id": result.inserted_id}, {"_id": 0}
            )

            if inserted_document is None:
                raise Exception

            return inserted_document
        except DuplicateKeyError as e:
            logger.error(f"Error inserting a duplicate document: {document}: \n{e}")
            raise ResourceDuplication(message="The document already exists.")
        except PyMongoError as e:
            logger.error(
                (
                    f"Error inserting a document: {document}"
                    f"into the collection {collection} of the database {database}: \n{e}"
                )
            )
            return dict()
        except Exception as e:
            logger.exception(
                (
                    f"Unexpected error inserting a document: {document}"
                    f"into the collection {collection} of the database {database}: \n{e}"
                )
            )
            raise e

    @sync_ensure_db_collection_exists
    def insert_many(
        self, database: str, collection: str, documents: list[dict[str, Any]]
    ) -> None:
        """
        Inseurt multiple documents
        """
        try:
            collection_driver: SyncCollection[dict[str, Any]] = self.sync_driver[
                database
            ][collection]
            _ = collection_driver.insert_many(documents)
            logger.info(
                (
                    f"Successfully inserted multiple documents: {documents}"
                    f"into the collection {collection} of the database {database}"
                )
            )
        except PyMongoError as e:
            logger.error(
                (
                    f"Error inserting multiple documents: {documents}"
                    f"into the collection {collection} of the database {database}: \n{e}"
                )
            )
        except Exception as e:
            logger.exception(
                (
                    f"Unexpected error inserting multiple documents: {documents}"
                    f"into the collection {collection} of the database {database}: \n{e}"
                )
            )
            raise e

    @async_ensure_db_collection_exists
    async def find_one(
        self,
        database: str,
        collection: str,
        query: dict[str, Any],
        projection: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """
        Find a single document matching the query.
        """
        collection_driver: AsyncCollection[dict[str, Any]] = self.async_driver[
            database
        ][collection]

        try:
            document: dict[str, Any] | None = await collection_driver.find_one(
                query, projection
            )
        except PyMongoError as e:
            logger.error(
                (
                    f"Error finding a document matching the query: {query}"
                    f"in the collection {collection} of the database {database}: \n{e}"
                )
            )
            raise e
        except Exception as e:
            logger.exception(
                (
                    f"Unexpected error finding doc with query: {query}, projection: {projection}"
                    f"of the collection {collection} of the database {database}: \n{e}"
                )
            )
            raise e

        if document is None:
            raise ResourceNotFound(f"No document found matching the query: {query}")

        return document

    @async_ensure_db_collection_exists
    async def find_many(
        self,
        database: str,
        collection: str,
        query: dict[str, Any],
        projection: dict[str, int] | None = None,
        limit: int = 0,
        sort: list[Any] | None = None,
        skip: int = 0,
    ) -> list[dict[str, Any]]:
        """
        Find multiple documents matching the query.
        Optionally limit, sort, or skip results.
        """
        collection_driver: AsyncCollection[dict[str, Any]] = self.async_driver[
            database
        ][collection]

        try:
            cursor: AgnosticCursor[dict[str, Any]] = collection_driver.find(
                query, projection
            ).skip(skip)
            if sort:
                _ = cursor.sort(sort)
            if limit:
                _ = cursor.limit(limit)

            documents: list[dict[str, Any]] = await cursor.to_list(length=None)
        except PyMongoError as e:
            logger.error(
                (
                    f"Error finding documents matching the query: {query},"
                    f"projection: {projection}, limit: {limit}, sort: {sort}, skip: {skip}"
                    f"in the collection {collection} of the database {database}: \n{e}"
                )
            )
            raise e
        except Exception as e:
            logger.exception(
                (
                    f"Unexpected error finding docs with query: {query}, projection: {projection},"
                    f"of the collection {collection} of the database {database}: \n{e}"
                    f"limit: {limit}, sort: {sort}, skip: {skip}"
                )
            )
            raise e

        if not documents:
            raise ResourceNotFound(
                f"No documents found matching the query: {query}, projection: {projection}"
            )
        return documents

    @sync_ensure_db_collection_exists
    def update_one(
        self,
        database: str,
        collection: str,
        query: dict[str, Any],
        update: dict[str, Any],
        upsert: bool = False,
    ) -> None:
        """
        Update a single document matching the query.
        """
        collection_driver: SyncCollection[dict[str, Any]] = self.sync_driver[database][
            collection
        ]
        try:
            result: UpdateResult = collection_driver.update_one(
                query, update, upsert=upsert
            )
        except DuplicateKeyError as e:
            logger.error(f"Error updating a document: \n{e}")
            raise ResourceDuplication(message="The new value already exists.")
        except PyMongoError as e:
            logger.error(
                (
                    f"Error updating a document matching the query: {query}"
                    f"with the update: {update}"
                    f"in the collection {collection} of the database {database}: \n{e}"
                )
            )
            raise e
        except Exception as e:
            logger.exception(
                (
                    f"Unexpected error updating a document with query: {query}, update: {update}"
                    f"of the collection {collection} of the database {database}: \n{e}"
                )
            )
            raise e
        if result.modified_count == 0:
            raise ResourceNotFound(
                f"No document found matching the query: {query}, update: {update}"
            )
        logger.info(
            (
                f"Successfully updated a document matching the query: {query}"
                f"with the update: {update}"
                f"in the collection {collection} of the database {database}"
            )
        )

    @sync_ensure_db_collection_exists
    def update_many(
        self,
        database: str,
        collection: str,
        query: dict[str, Any],
        update: dict[str, Any],
        upsert: bool = False,
    ) -> None:
        """
        Update multiple documents matching the query.
        """
        collection_driver: SyncCollection[dict[str, Any]] = self.sync_driver[database][
            collection
        ]
        try:
            result: UpdateResult = collection_driver.update_many(
                query, {"$set": update}, upsert=upsert
            )
            if result.modified_count == 0:
                raise ResourceNotFound(
                    f"No documents found matching the query: {query}, update: {update}"
                )
            logger.info(
                (
                    f"Successfully updated multiple documents matching the query: {query}"
                    f"with the update: {update}"
                    f"in the collection {collection} of the database {database}"
                )
            )
        except PyMongoError as e:
            logger.error(
                (
                    f"Error updating multiple documents matching the query: {query}"
                    f"with the update: {update}"
                    f"in the collection {collection} of the database {database}: \n{e}"
                )
            )
            raise e
        except Exception as e:
            logger.exception(
                (
                    f"Unexpected error updating multiple documents with query: {query}, update: {update}"
                    f"of the collection {collection} of the database {database}: \n{e}"
                )
            )
            raise e

    @sync_ensure_db_collection_exists
    def delete_one(self, database: str, collection: str, query: dict[str, Any]) -> None:
        """
        Delete a single document matching the query.
        """
        collection_driver: SyncCollection[dict[str, Any]] = self.sync_driver[database][
            collection
        ]
        try:
            result = collection_driver.delete_one(query)
        except PyMongoError as e:
            logger.error(
                (
                    f"Error deleting a document matching the query: {query}"
                    f"in the collection {collection} of the database {database}: \n{e}"
                )
            )
            raise e
        except Exception as e:
            logger.exception(
                (
                    f"Unexpected error deleting a document with query: {query}"
                    f"of the collection {collection} of the database {database}: \n{e}"
                )
            )
            raise e

        if result.deleted_count == 0:
            raise ResourceNotFound(f"No document found matching the query: {query}")

        logger.info(
            (
                f"Successfully deleted a document matching the query: {query}"
                f"in the collection {collection} of the database {database}"
            )
        )

    @sync_ensure_db_collection_exists
    def delete_many(
        self, database: str, collection: str, query: dict[str, Any]
    ) -> None:
        """
        Delete multiple documents matching the query.
        """
        collection_driver: SyncCollection[dict[str, Any]] = self.sync_driver[database][
            collection
        ]
        try:
            result = collection_driver.delete_many(query)
        except PyMongoError as e:
            logger.error(
                (
                    f"Error deleting multiple documents matching the query: {query}"
                    f"in the collection {collection} of the database {database}: \n{e}"
                )
            )
            raise e
        except Exception as e:
            logger.exception(
                (
                    f"Unexpected error deleting multiple documents with query: {query}"
                    f"of the collection {collection} of the database {database}: \n{e}"
                )
            )
            raise e

        if result.deleted_count == 0:
            raise ResourceNotFound(f"No documents found matching the query: {query}")

        logger.info(
            (
                f"Successfully deleted multiple documents matching the query: {query}"
                f"in the collection {collection} of the database {database}"
            )
        )

    @async_ensure_db_collection_exists
    async def count_documents(
        self, database: str, collection: str, query: dict[str, Any]
    ) -> int:
        """
        Count the number of documents matching the query.
        """
        collection_driver: AsyncCollection[dict[str, Any]] = self.async_driver[
            database
        ][collection]
        try:
            count: int = await collection_driver.count_documents(query)
            return count
        except PyMongoError as e:
            logger.error(
                (
                    f"Error counting documents matching the query: {query}"
                    f"in the collection {collection} of the database {database}: \n{e}"
                )
            )
            raise e
        except Exception as e:
            logger.exception(
                (
                    f"Unexpected error counting documents with query: {query}"
                    f"of the collection {collection} of the database {database}: \n{e}"
                )
            )
            raise e

    # ====================
    # Aggregation Operations
    # ====================
    @sync_ensure_db_collection_exists
    def aggregate(
        self, database: str, collection: str, pipeline: list[dict[str, Any]]
    ) -> list[Any]:
        """
        Perform an aggregation operation on the collection.
        """
        collection_driver: SyncCollection[dict[str, Any]] = self.sync_driver[database][
            collection
        ]
        try:
            cursor: CommandCursor[dict[str, Any]] = collection_driver.aggregate(
                pipeline
            )
            return cursor.to_list(length=None)
        except PyMongoError as e:
            logger.error(
                (
                    f"Error aggregating pipeline: {pipeline}"
                    f"in the collection {collection} of the database {database}: \n{e}"
                )
            )
            raise e
        except Exception as e:
            logger.exception(
                (
                    f"Unexpected error aggregating pipeline: {pipeline}"
                    f"of the collection {collection} of the database {database}: \n{e}"
                )
            )
            raise e

    # ====================
    # Index Management
    # ====================
    @sync_ensure_db_collection_exists
    def drop_index(self, database: str, collection: str, keys: list[str]) -> None:
        """
        Drop an index from the collection.
        """
        collection_driver: SyncCollection[dict[str, Any]] = self.sync_driver[database][
            collection
        ]
        try:
            collection_driver.drop_index(keys)
            logger.info(
                (
                    f"Successfully dropped the index: {keys}"
                    f"from the collection {collection} of the database {database}"
                )
            )
        except PyMongoError as e:
            logger.error(
                (
                    f"Error dropping the index: {keys}"
                    f"from the collection {collection} of the database {database}: \n{e}"
                )
            )
            raise e
        except Exception as e:
            logger.exception(
                (
                    f"Unexpected error dropping the index: {keys}"
                    f"of the collection {collection} of the database {database}: \n{e}"
                )
            )
            raise e

    @sync_ensure_db_collection_exists
    def list_index(self, database: str, collection: str) -> dict[str, Any]:
        """
        List all indexes in the collection.
        """
        collection_driver: SyncCollection[dict[str, Any]] = self.sync_driver[database][
            collection
        ]
        try:
            return dict(collection_driver.index_information())
        except PyMongoError as e:
            logger.error(
                (
                    f"Error listing indexes in the collection {collection}"
                    f"of the database {database}: \n{e}"
                )
            )
            raise e
        except Exception as e:
            logger.exception(
                (
                    f"Unexpected error listing indexes in the collection {collection}"
                    f"of the database {database}: \n{e}"
                )
            )
            raise e
