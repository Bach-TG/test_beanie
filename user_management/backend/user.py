import logging
from typing import Any
from uuid import UUID

from beanie.exceptions import RevisionIdWasChanged
from pymongo.errors import DuplicateKeyError

from database.mongo.schema import User, UserView
from hooks.error import ResourceDuplication, ResourceNotFound

logger = logging.getLogger(__name__)


class WriteOperation:
    @staticmethod
    async def create_user(
        user_input: dict[str, Any],
    ) -> User:
        new_user: User = User(**user_input)
        logger.info(f"Creating user with data: {new_user}")

        try:
            inserted_user: User = await new_user.insert()
        except DuplicateKeyError as e:
            logger.warning(f"Duplicate key error: {e}")
            raise ResourceDuplication

        return inserted_user

    # TODO: Refactor this method to use a more flexible search mechanism
    @staticmethod
    async def update_user(
        id: UUID,
        user_wallet: str | None,
        telegram_id: str | None,
        other_id: str | None,
        metadata: dict[str, Any] | None,
    ) -> None:
        found_user: User | None = await User.get(id)
        if found_user is None:
            raise ResourceNotFound(f"User with ID {id} not found.")

        if user_wallet is not None:
            found_user.wallet = user_wallet
        if telegram_id is not None:
            found_user.telegram_id = telegram_id
        if other_id is not None:
            found_user.other_id = other_id
        if metadata is not None:
            found_user.metadata = metadata

        logger.info(
            f"Updating user with ID {id} with changes: {found_user.get_changes()} "
        )

        try:
            _ = await found_user.save_changes()
        # NOTE: Beanie has a bug in the duplication checking mechanism in the state management
        except RevisionIdWasChanged as e:
            logger.warning(f"Duplicate key error: {e}")
            raise ResourceDuplication

    @staticmethod
    async def delete_user(id: UUID) -> None:
        deleted_user = await User.find_one(User.id == id).delete()
        if deleted_user is None:
            raise ResourceNotFound(f"User with ID {id} not found.")


class ReadOperation:
    @staticmethod
    async def is_exists(id: UUID) -> bool:
        is_existed: bool = await User.find(User.id == id).exists()
        return is_existed

    @staticmethod
    async def is_of_chatbot(id: UUID, chatbot_id: UUID) -> bool:
        found_user: User | None = await User.find_one(
            User.id == id,
            User.from_chatbot.id == chatbot_id,  # pyright: ignore[reportUnknownArgumentType, reportUnknownMemberType, reportAttributeAccessIssue]
        )
        if found_user is None:
            return False
        else:
            return True

    @staticmethod
    async def get_user_data(
        id: UUID | None = None,
        wallet: str | None = None,
        telegram_id: str | None = None,
        other_id: str | None = None,
        chatbot_id: UUID | None = None,
    ) -> list[UserView]:
        if (
            not id
            and not wallet
            and not telegram_id
            and not other_id
            and not chatbot_id
        ):
            raise ValueError("At least one of IDs must be provided")

        # Check and create the list of query conditions
        query_conditions: list[Any] = []
        if id is not None:
            query_conditions.append(User.id == id)
        if wallet is not None:
            query_conditions.append(User.wallet == wallet)
        if telegram_id is not None:
            query_conditions.append(User.telegram_id == telegram_id)
        if other_id is not None:
            query_conditions.append(User.other_id == other_id)
        if chatbot_id is not None:
            query_conditions.append(User.from_chatbot.id == chatbot_id)  # pyright: ignore[ reportUnknownMemberType, reportAttributeAccessIssue]

        logger.info(f"Query conditions for user search: {query_conditions}")

        found_users: list[UserView] = []
        found_users.extend(
            await User.find(*query_conditions, fetch_links=True)
            .project(UserView)
            .to_list()
        )

        if not found_users:
            raise ResourceNotFound("No users found.")

        logger.info(f"Found users: {found_users}")
        return found_users

    @staticmethod
    async def count(chatbot_id: UUID) -> int:
        # Check and create the list of query conditions

        count = await User.find(User.from_chatbot.id == chatbot_id).count()  # pyright: ignore[reportUnknownMemberType, reportAttributeAccessIssue, reportUnknownArgumentType]

        return count
