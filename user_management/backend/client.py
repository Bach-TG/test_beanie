import logging
from typing import Any
from uuid import UUID

from beanie.exceptions import RevisionIdWasChanged
from pymongo.errors import DuplicateKeyError

from database.mongo.schema import Client, ClientView
from hooks.error import ResourceDuplication, ResourceNotFound

logger = logging.getLogger(__name__)


class WriteOperation:
    @staticmethod
    async def create_client(
        client_input: dict[str, Any],
    ) -> Client:
        new_client: Client = Client(**client_input)

        logger.info(f"Creating client with data: {new_client}")

        try:
            inserted_client: Client = await new_client.insert()
        except DuplicateKeyError as e:
            logger.warning(f"Duplicate key error: {e}")
            raise ResourceDuplication

        return inserted_client

    @staticmethod
    async def update_client(
        id: UUID, name: str | None = None, metadata: dict[str, Any] | None = None
    ) -> None:
        found_client: Client | None = await Client.get(id)
        if found_client is None:
            raise ResourceNotFound(f"Client with ID {id} not found.")

        if name:
            found_client.name = name
        if metadata:
            found_client.metadata = metadata

        logger.info(
            f"Updating client with ID {id} with changes: {found_client.get_changes()} "
        )
        try:
            _ = await found_client.save_changes()
        # NOTE: Beanie has a bug in the duplication checking mechanism in the state management
        except RevisionIdWasChanged as e:
            logger.warning(f"Duplicate key error: {e}")
            raise ResourceDuplication


class ReadOperation:
    @staticmethod
    async def is_existed(id: UUID) -> bool:
        is_existed: bool = await Client.find(Client.id == id).exists()
        return is_existed

    # TODO: Refactor this method to use a more flexible search mechanism
    @staticmethod
    async def read_client_data(
        id: UUID | None = None,
        wallet: str | None = None,
        name: str | None = None,
    ) -> ClientView:
        if not id and not wallet and not name:
            raise ValueError(
                "At least one of the client_uuid or client_wallet or name must be provided."
            )

        found_client: ClientView | None = None

        if id is not None:
            logger.info(f"Searching client with ID: {id}")
            found_client = await Client.find_one(Client.id == id).project(ClientView)
        elif wallet is not None:
            logger.info(f"Searching client with wallet: {wallet}")
            found_client = await Client.find_one(Client.wallet == wallet).project(
                ClientView
            )
        elif name is not None:
            logger.info(f"Searching client with name: {name}")
            found_client = await Client.find_one(Client.name == name).project(
                ClientView
            )
        logger.info(f"Found client: {found_client}")

        if found_client is None:
            raise ResourceNotFound("The client is not found.")

        return found_client
