import asyncio
import logging
from typing import Any
from uuid import UUID

from beanie import DeleteRules

from database.mongo.schema import Conversation, ConversationPagination, ConversationView
from hooks.error import ResourceNotFound

logger = logging.getLogger(__name__)


class WriteOperation:
    @staticmethod
    async def create_conversation(
        conversation_input: dict[str, Any],
    ) -> Conversation:
        new_conversation: Conversation = Conversation(**conversation_input)
        logger.info(f"Creating conversation with data: {new_conversation}")

        try:
            inserted_conversation: Conversation = await new_conversation.insert()
        except Exception as e:
            logger.exception(f"Error creating conversation: {e}")
            raise

        return inserted_conversation

    # Delete conversations from chatbot and session, not from user or directly because of the business logic
    @staticmethod
    async def delete_conversations(
        bottom_up_delete: bool,
        chatbot_id: UUID | None = None,
        session_id: UUID | None = None,
    ) -> None:
        if not chatbot_id and not session_id:
            raise ValueError("At least one of the IDs should be provided")
        elif chatbot_id and session_id:
            raise ValueError("Only one of the IDs should be provided")

        link_rule = (
            DeleteRules.DELETE_LINKS if bottom_up_delete else DeleteRules.DO_NOTHING
        )
        fetch_links = True if bottom_up_delete else False

        if chatbot_id is not None:
            logger.info(f"Deleting conversations with chatbot ID: {chatbot_id}")
            conversations = await Conversation.find(
                Conversation.from_chatbot.id == chatbot_id,  # pyright: ignore[reportUnknownArgumentType, reportUnknownMemberType, reportAttributeAccessIssue]
                fetch_links=fetch_links,
                nesting_depth=1,
            ).to_list()
            if len(conversations) == 0:
                raise ResourceNotFound(
                    f"No conversations found for chatbot ID: {chatbot_id}"
                )
            delete_tasks = [
                conversation.delete(link_rule=link_rule)
                for conversation in conversations
            ]
            _ = await asyncio.gather(*delete_tasks)
        elif session_id is not None:
            logger.info(f"Deleting conversations with session ID: {session_id}")
            conversations = await Conversation.find(
                Conversation.from_session.id == session_id  # pyright: ignore[reportUnknownArgumentType, reportUnknownMemberType, reportAttributeAccessIssue]
            ).delete()
            if conversations is None:
                raise ResourceNotFound(
                    f"No conversations found for session ID: {session_id}"
                )

    @staticmethod
    async def update_conversation(id: UUID, metadata: dict[str, Any]) -> None:
        found_conversation: Conversation | None = await Conversation.get(id)
        if found_conversation is None:
            raise ValueError(f"Conversation with ID {id} not found.")

        found_conversation.metadata = metadata

        logger.info(
            f"Updating conversation with ID {id} with changes: {found_conversation.get_changes()} "
        )
        try:
            _ = await found_conversation.save_changes()
        except Exception as e:
            logger.error(f"Error updating conversation: {e}")
            raise


class ReadOperation:
    @staticmethod
    async def get_conversation_data(
        page: int,
        page_size: int,
        id: UUID | None = None,
        chatbot_id: UUID | None = None,
        user_id: UUID | None = None,
        session_id: UUID | None = None,
    ) -> ConversationPagination:
        """
        Retrieve conversations by various identifiers with pagination support.

        Args:
            page: int - The page number to retrieve (1-indexed)
            page_size: int - Number of items per page
            id: UUID | None - Filter by conversation ID
            chatbot_id: UUID | None - Filter by chatbot ID
            user_id: UUID | None - Filter by user ID
            session_id: UUID | None - Filter by session ID

        Returns:
            ConversationPagination object containing paginated conversation data
        """
        if not id and not chatbot_id and not user_id and not session_id:
            raise ValueError("At least one of IDs must be provided")

        query_conditions: list[Any] = []
        if id is not None:
            query_conditions.append(Conversation.id == id)
        if chatbot_id is not None:
            query_conditions.append(Conversation.from_chatbot.id == chatbot_id)  # pyright: ignore[reportUnknownMemberType, reportAttributeAccessIssue]
        if user_id is not None:
            query_conditions.append(Conversation.from_user.id == user_id)  # pyright: ignore[reportUnknownMemberType, reportAttributeAccessIssue]
        if session_id is not None:
            query_conditions.append(Conversation.from_session.id == session_id)  # pyright: ignore[reportUnknownMemberType, reportAttributeAccessIssue]

        # Pagination logic
        total_conversations: int = await Conversation.find(*query_conditions).count()
        skip: int = (page - 1) * page_size
        total_pages: int = (total_conversations + page_size - 1) // page_size
        found_conversations: list[ConversationView] = []

        logger.info(f"Retrieving conversations with conditions: {query_conditions}")

        found_conversations.extend(
            await Conversation.find(*query_conditions)
            .sort("-created_at")
            .skip(skip)
            .project(ConversationView)
            .limit(page_size)
            .to_list()
        )

        if not found_conversations:
            raise ResourceNotFound("Conversation not found with the given ID(s)")

        logger.info(f"Found {total_conversations} conversations!")
        return ConversationPagination(
            total_conversations=total_conversations,
            current_page=page,
            page_size=page_size,
            conversations=found_conversations,
            total_pages=total_pages,
        )

    @staticmethod
    async def count(
        chatbot_id: UUID | None = None, session_id: UUID | None = None
    ) -> int:
        if not chatbot_id and not session_id:
            raise ValueError("At least one of the IDs should be provided")

        # Check and create the list of query conditions
        query_conditions: list[Any] = []
        if chatbot_id is not None:
            query_conditions.append(Conversation.from_chatbot.id == chatbot_id)  # pyright: ignore[reportUnknownMemberType, reportAttributeAccessIssue]
        if session_id is not None:
            query_conditions.append(Conversation.from_session.id == session_id)  # pyright: ignore[reportUnknownMemberType, reportAttributeAccessIssue]

        count = await Conversation.find(*query_conditions).count()

        return count
