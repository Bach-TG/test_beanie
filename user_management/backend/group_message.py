import asyncio
import logging
from typing import Any
from uuid import UUID

from database.mongo.schema import (
    GroupChatMessage,
    GroupChatMessagePagination,
    GroupChatMessageView,
)
from hooks.error import ResourceNotFound

logger = logging.getLogger(__name__)


class WriteOperation:
    @staticmethod
    async def create_message(
        message_input: dict[str, Any],
    ) -> GroupChatMessage:
        new_message: GroupChatMessage = GroupChatMessage(**message_input)
        logger.info(f"Creating group message with data: {new_message}")

        try:
            inserted_message: GroupChatMessage = await new_message.insert()
        except Exception as e:
            logger.exception(f"Error creating group conversation: {e}")
            raise

        return inserted_message

    # Delete all messages from the group chat, indentified by the chatbot ID
    @staticmethod
    async def delete_all_messages(
        chatbot_id: UUID,
    ) -> None:
        logger.info(f"Deleting group messages with chatbot ID: {chatbot_id}")
        messages = await GroupChatMessage.find(
            GroupChatMessage.from_chatbot.id == chatbot_id,  # pyright: ignore[reportUnknownArgumentType, reportUnknownMemberType, reportAttributeAccessIssue]
        ).to_list()
        if len(messages) == 0:
            raise ResourceNotFound(
                f"No group messages found for chatbot ID: {chatbot_id}"
            )
        delete_tasks = [message.delete() for message in messages]
        _ = await asyncio.gather(*delete_tasks)

    @staticmethod
    async def update_message(id: UUID, metadata: dict[str, Any]) -> None:
        found_message: GroupChatMessage | None = await GroupChatMessage.get(id)
        if found_message is None:
            raise ValueError(f"Group message with ID {id} not found.")

        found_message.metadata = metadata

        logger.info(
            f"Updating message with ID {id} with changes: {found_message.get_changes()} "
        )
        try:
            _ = await found_message.save_changes()
        except Exception as e:
            logger.exception(f"Error updating message: {e}")
            raise


class ReadOperation:
    @staticmethod
    async def is_existed(id: UUID) -> bool:
        is_existed: bool = await GroupChatMessage.find(
            GroupChatMessage.id == id
        ).exists()
        return is_existed

    @staticmethod
    async def get_message_data(
        page: int,
        page_size: int,
        id: UUID | None = None,
        chatbot_id: UUID | None = None,
        user_id: UUID | None = None,
        reply_to: UUID | None = None,
    ) -> GroupChatMessagePagination:
        """
        Retrieve group chat messages with pagination support.

        Args:
            page: int - page number (starting from 1)
            page_size: int - number of items per page
            id: UUID | None - filter by specific message ID
            chatbot_id: UUID | None - filter by chatbot ID
            user_id: UUID | None - filter by user ID
            reply_to: UUID | None - filter by parent message ID

        Returns:
            GroupChatMessagePagination - contains pagination metadata and the list of messages

        Raises:
            ValueError - if no filter parameters are provided
            ResourceNotFound - if no messages match the criteria
        """
        if not id and not chatbot_id and not user_id and not reply_to:
            raise ValueError("At least one of IDs must be provided")

        query_conditions: list[Any] = []
        if id is not None:
            query_conditions.append(GroupChatMessage.id == id)
        if chatbot_id is not None:
            query_conditions.append(
                GroupChatMessage.from_chatbot.id == chatbot_id  # pyright: ignore[reportUnknownMemberType, reportAttributeAccessIssue]
            )
        # user and reply_to can be none sau we need to ignore reportOptionalMemberAccess
        if user_id is not None:
            query_conditions.append(
                GroupChatMessage.from_user.id == user_id  # pyright: ignore[reportUnknownMemberType, reportAttributeAccessIssue, reportOptionalMemberAccess]
            )
        if reply_to is not None:
            query_conditions.append(
                GroupChatMessage.reply_to.id == reply_to  # pyright: ignore[reportUnknownMemberType, reportAttributeAccessIssue, reportOptionalMemberAccess]
            )

        # Pagination logic
        total_messages: int = await GroupChatMessage.find(*query_conditions).count()
        skip: int = (page - 1) * page_size
        total_pages: int = (total_messages + page_size - 1) // page_size
        found_messages: list[GroupChatMessageView] = []

        logger.info(f"Retrieving group messages with conditions: {query_conditions}")

        found_messages.extend(
            await GroupChatMessage.find(
                *query_conditions, fetch_links=True, nesting_depth=1
            )
            .sort("-created_at")
            .skip(skip)
            .project(GroupChatMessageView)
            .limit(page_size)
            .to_list()
        )

        if not found_messages:
            raise ResourceNotFound("Messages are not found with the given ID(s)")

        logger.info(f"Found {total_messages} messages!")
        return GroupChatMessagePagination(
            total_messages=total_messages,
            current_page=page,
            page_size=page_size,
            total_pages=total_pages,
            messages=found_messages,
        )
