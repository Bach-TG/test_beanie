import logging
from typing import Any, Literal, overload
from uuid import UUID

from beanie.exceptions import RevisionIdWasChanged
from beanie.odm.operators.find.comparison import NE
from pymongo.errors import DuplicateKeyError

from database.mongo.schema import (
    Chatbot,
    ChatbotContact,
    ChatbotPrivatePagination,
    ChatbotPrivateView,
    ChatbotPublicPagination,
    ChatbotPublicView,
    ChatbotScope,
    ChatbotSignalActionPair,
    ChatbotStatus,
    ChatbotTelegramActivePagination,
    ChatbotTelegramActiveView,
    ChatbotViewChoice,
    TwitterIDs,
)
from hooks.error import ResourceDuplication, ResourceNotFound

logger = logging.getLogger(__name__)


class WriteOperation:
    @staticmethod
    async def create_chatbot(
        chatbot_input: dict[str, Any],
    ) -> Chatbot:
        new_chatbot: Chatbot = Chatbot(**chatbot_input)

        logger.info(f"Creating chatbot with data: {new_chatbot}")

        try:
            inserted_chatbot: Chatbot = await new_chatbot.insert()
        except DuplicateKeyError as e:
            logger.warning(f"Duplicate key error: {e}")
            raise ResourceDuplication

        return inserted_chatbot

    @staticmethod
    async def update_chatbot(
        id: UUID,
        enabled: bool | None = None,
        status: ChatbotStatus | None = None,
        name: str | None = None,
        contact: ChatbotContact | None = None,
        scope: ChatbotScope | None = None,
        signals: ChatbotSignalActionPair | None = None,
        bio: str | None = None,
        personality: str | None = None,
        communication_style: str | None = None,
        response_length: int | None = None,
        telegram_token: str | None = None,
        twitter_ids: TwitterIDs | None = None,
        metadata: dict[str, Any] | None = None,
        add_user: bool = False,
        add_conversation: bool = False,
    ) -> None:
        """
        Update an existing chatbot.

        Args:
            id: UUID of the chatbot to update
            enabled: Optional boolean to update enabled status
            status: Optional ChatbotStatus to update status
            name: Optional string to update name
            contact: Optional ChatbotContact to update contact information
            scope: Optional ChatbotScope to update scope
            signals: Optional ChatbotSignalActionPair to update signals
            bio: Optional string to update bio
            personality: Optional string to update personality
            communication_style: Optional string to update communication style
            response_length: Optional int to update response length
            telegram_token: Optional string to update Telegram token
            twitter_ids: Optional TwitterIDs to update Twitter ids
            metadata: Optional dict to update metadata
            add_user: Boolean flag to increment user count by 1
            add_conversation: Boolean flag to increment conversation count by 1

        Raises:
            ResourceNotFound: If the chatbot with the given ID is not found
            ResourceDuplication: If an update would cause a duplicate key error
        """
        found_chatbot: Chatbot | None = await Chatbot.get(id)
        if found_chatbot is None:
            raise ResourceNotFound(f"Chatbot with ID {id} not found.")

        if enabled is not None:
            found_chatbot.enabled = enabled
        if status is not None:
            found_chatbot.status = status
        if name is not None:
            found_chatbot.name = name
        if contact is not None:
            found_chatbot.contact = contact
        if scope is not None:
            found_chatbot.scope = scope
        if signals is not None:
            found_chatbot.signals = signals
        if bio is not None:
            found_chatbot.bio = bio
        if personality is not None:
            found_chatbot.personality = personality
        if communication_style is not None:
            found_chatbot.communication_style = communication_style
        if response_length is not None:
            found_chatbot.response_length = response_length
        if telegram_token is not None:
            found_chatbot.telegram_token = telegram_token
        if twitter_ids is not None:
            found_chatbot.twitter_ids = twitter_ids
        if metadata is not None:
            found_chatbot.metadata = metadata
        if add_user:
            found_chatbot.number_of_users += 1
        if add_conversation:
            found_chatbot.number_of_conversations += 1

        logger.info(
            f"Updating chatbot with ID {id} with changes: {found_chatbot.get_changes()} "
        )

        try:
            _ = await found_chatbot.save_changes()
        # NOTE: Beanie has a bug in the duplication checking mechanism in the state management
        except RevisionIdWasChanged as e:
            logger.warning(f"Duplicate key error: {e}")
            raise ResourceDuplication

    @staticmethod
    async def delete_chatbot(id: UUID, client_id: UUID) -> None:
        logger.info(f"Deleting chatbot with uuid: {id}")
        found_chatbot: Chatbot | None = await Chatbot.find_one(
            Chatbot.id == id,
            Chatbot.from_client.id == client_id,  # pyright: ignore[reportUnknownArgumentType, reportUnknownMemberType, reportAttributeAccessIssue]
        )
        if found_chatbot is None:
            raise ResourceNotFound(f"Chatbot with ID {id} not found.")
        _ = await found_chatbot.delete()


class ReadOperation:
    @staticmethod
    async def is_existed(
        id: UUID | None = None,
        name: str | None = None,
        telegram_token: str | None = None,
        twitter_account_id: str | None = None,
        twitter_client_id: str | None = None,
    ) -> bool:
        if (
            id is None
            and name is None
            and telegram_token is None
            and twitter_account_id is None
            and twitter_client_id is None
        ):
            raise ValueError(
                "Blank query! At least one identity must be provided to search for a chatbot."
            )

        query_conditions: list[Any] = []
        if id is not None:
            query_conditions.append(Chatbot.id == id)
        if name is not None:
            query_conditions.append(Chatbot.name == name)
        if telegram_token is not None:
            query_conditions.append(Chatbot.telegram_token == telegram_token)
        if twitter_account_id is not None:
            query_conditions.append(
                Chatbot.twitter_ids.twitter_account_id == twitter_account_id  # pyright: ignore[reportOptionalMemberAccess]
            )
        if twitter_client_id is not None:
            query_conditions.append(
                Chatbot.twitter_ids.twitter_client_id == twitter_client_id  # pyright: ignore[reportOptionalMemberAccess]
            )

        is_existed: bool = await Chatbot.find(*query_conditions).exists()

        return is_existed

    @staticmethod
    async def is_owned(id: UUID, client_wallet: str) -> bool:
        found_chatbot: Chatbot | None = await Chatbot.find_one(
            Chatbot.id == id,
            Chatbot.from_client.wallet == client_wallet,  # pyright: ignore[reportUnknownArgumentType, reportUnknownMemberType, reportAttributeAccessIssue]
            fetch_links=True,
        )
        if found_chatbot is None:
            return False
        return True

    @overload
    @staticmethod
    async def get_chatbot_data(
        view_choice: Literal[ChatbotViewChoice.PUBLIC],
        page: int = 1,
        page_size: int = 10,
        id: UUID | None = None,
        telegram_token: str | None = None,
        twitter_account_id: str | None = None,
        twitter_client_id: str | None = None,
        name: str | None = None,
        client_id: UUID | None = None,
        enabled: bool | None = None,
        status: ChatbotStatus | None = None,
        scope: ChatbotScope | None = None,
        fetch_links: bool = False,
        filter_not_null_telegram: bool = False,
        filter_not_null_twitter: bool = False,
    ) -> ChatbotPublicPagination: ...

    @overload
    @staticmethod
    async def get_chatbot_data(
        view_choice: Literal[ChatbotViewChoice.PRIVATE],
        page: int = 1,
        page_size: int = 10,
        id: UUID | None = None,
        telegram_token: str | None = None,
        twitter_account_id: str | None = None,
        twitter_client_id: str | None = None,
        name: str | None = None,
        client_id: UUID | None = None,
        enabled: bool | None = None,
        status: ChatbotStatus | None = None,
        scope: ChatbotScope | None = None,
        fetch_links: bool = False,
        filter_not_null_telegram: bool = False,
        filter_not_null_twitter: bool = False,
    ) -> ChatbotPrivatePagination: ...

    @overload
    @staticmethod
    async def get_chatbot_data(
        view_choice: Literal[ChatbotViewChoice.TELEGRAM_ACTIVE],
        page: int = 1,
        page_size: int = 10,
        id: UUID | None = None,
        telegram_token: str | None = None,
        twitter_account_id: str | None = None,
        twitter_client_id: str | None = None,
        name: str | None = None,
        client_id: UUID | None = None,
        enabled: bool | None = None,
        status: ChatbotStatus | None = None,
        scope: ChatbotScope | None = None,
        fetch_links: bool = False,
        filter_not_null_telegram: bool = False,
        filter_not_null_twitter: bool = False,
    ) -> ChatbotTelegramActivePagination: ...

    @staticmethod
    async def get_chatbot_data(
        view_choice: ChatbotViewChoice,
        page: int = 1,
        page_size: int = 10,
        id: UUID | None = None,
        telegram_token: str | None = None,
        twitter_account_id: str | None = None,
        twitter_client_id: str | None = None,
        name: str | None = None,
        client_id: UUID | None = None,
        enabled: bool | None = None,
        status: ChatbotStatus | None = None,
        scope: ChatbotScope | None = None,
        fetch_links: bool = False,
        filter_not_null_telegram: bool = False,
        filter_not_null_twitter: bool = False,
    ) -> (
        ChatbotPublicPagination
        | ChatbotPrivatePagination
        | ChatbotTelegramActivePagination
    ):
        if (
            id is None
            and telegram_token is None
            and twitter_account_id is None
            and twitter_client_id is None
            and name is None
            and client_id is None
            and enabled is None
            and status is None
            and scope is None
        ):
            raise ValueError(
                "Blank query! At least one identity must be provided to search for a chatbot."
            )

        # Check and create the list of query conditions
        query_conditions: list[Any] = []
        if id is not None:
            query_conditions.append(Chatbot.id == id)
        if telegram_token is not None:
            query_conditions.append(Chatbot.telegram_token == telegram_token)
        # NOTE: ignore reportOptionalMemberAccess for this condition since the search query would be converted before letting mongodb handle it, the error only raises on type checking
        if twitter_account_id is not None:
            query_conditions.append(
                Chatbot.twitter_ids.twitter_account_id == twitter_account_id  # pyright: ignore[reportOptionalMemberAccess]
            )
        if twitter_client_id is not None:
            query_conditions.append(
                Chatbot.twitter_ids.twitter_client_id == twitter_client_id  # pyright: ignore[reportOptionalMemberAccess]
            )
        if name is not None:
            query_conditions.append(Chatbot.name == name)
        if client_id is not None:
            query_conditions.append(
                Chatbot.from_client.id == client_id,  # pyright: ignore[ reportUnknownMemberType, reportAttributeAccessIssue]
            )
        if enabled is not None:
            query_conditions.append(Chatbot.enabled == enabled)
        if status is not None:
            query_conditions.append(Chatbot.status == status)
        if scope is not None:
            query_conditions.append(Chatbot.scope == scope)

        # Use NE (not equal) operator to filter out null values
        if filter_not_null_telegram:
            query_conditions.append(NE(Chatbot.telegram_token, None))
        if filter_not_null_twitter:
            query_conditions.append(NE(Chatbot.twitter_ids, None))
            query_conditions.append(NE(Chatbot.twitter_ids.twitter_account_id, None))  # pyright: ignore[reportOptionalMemberAccess]
            query_conditions.append(NE(Chatbot.twitter_ids.twitter_client_id, None))  # pyright: ignore[reportOptionalMemberAccess]

        # Use the appropriate projection based on the view choice
        if view_choice == ChatbotViewChoice.PUBLIC:
            project = ChatbotPublicView
        elif view_choice == ChatbotViewChoice.PRIVATE:
            project = ChatbotPrivateView
        elif view_choice == ChatbotViewChoice.TELEGRAM_ACTIVE:
            project = ChatbotTelegramActiveView

        found_chatbots: list[Any] = []

        logger.info(f"Finding chatbots with conditions: {query_conditions}")

        # Pagination logic
        total_chatbots: int = await Chatbot.find(*query_conditions).count()
        skip: int = (page - 1) * page_size
        total_pages: int = (total_chatbots + page_size - 1) // page_size

        found_chatbots.extend(
            await Chatbot.find(*query_conditions, fetch_links=fetch_links)
            .sort("-number_of_conversations")
            .skip(skip)
            .limit(page_size)
            .project(project)
            .to_list()
        )

        if not found_chatbots:
            logger.info("Chatbot not found with the given criteria.")
            raise ResourceNotFound("Chatbot is not found.")

        logger.info(f"Found {total_chatbots} chatbots!")

        # TODO: Merge these 3 Pagination models
        if view_choice == ChatbotViewChoice.PUBLIC:
            return ChatbotPublicPagination(
                total_chatbots=total_chatbots,
                current_page=page,
                page_size=page_size,
                total_pages=total_pages,
                chatbots=found_chatbots,
            )
        elif view_choice == ChatbotViewChoice.PRIVATE:
            return ChatbotPrivatePagination(
                total_chatbots=total_chatbots,
                current_page=page,
                page_size=page_size,
                total_pages=total_pages,
                chatbots=found_chatbots,
            )
        elif view_choice == ChatbotViewChoice.TELEGRAM_ACTIVE:
            return ChatbotTelegramActivePagination(
                total_chatbots=total_chatbots,
                current_page=page,
                page_size=page_size,
                total_pages=total_pages,
                chatbots=found_chatbots,
            )
