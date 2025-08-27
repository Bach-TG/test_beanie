from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status

from api import (
    ChatbotWriteOperation,
    GroupMessageReadOperation,
    GroupMessageWriteOperation,
    logger,
    models,
)
from api.config import Configs
from api.dependencies import (
    ChatbotIdDep,
    ChatbotIdDepOpt,
    IdDepOpt,
    MessageIdDepOpt,
    UserIdDepOpt,
    verify_access,
)
from database.mongo.schema import GroupChatMessage, GroupChatMessagePagination
from hooks.error import ResourceNotFound

router = APIRouter(
    prefix="/group-messages",
    tags=[Configs.get_conversation_tag()],
    dependencies=[Depends(verify_access)],
)


class Processor:
    """
    Processor class for group message-related operations.
    Provides static methods for creating and retrieving group messages.
    """

    @staticmethod
    async def create_message(
        from_chatbot: UUID,
        from_user: UUID | None,
        reply_to: UUID | None,
        message_input: models.MessageCreationInput,
    ) -> GroupChatMessage:
        """
        Create a new group chat message.

        Args:
            from_chatbot: UUID of the chatbot sending the message
            from_user: UUID of the user sending the message (optional)
            reply_to: UUID of the message being replied to (optional)
            message_input: An object containing:
                - content: str
                - metadata: dict

        Returns:
            The created group chat message object.
        """
        message_to_create: dict[str, Any] = message_input.model_dump()
        message_to_create["from_chatbot"] = from_chatbot
        message_to_create["from_user"] = from_user
        message_to_create["reply_to"] = reply_to

        try:
            created_message = await GroupMessageWriteOperation.create_message(
                message_to_create
            )

            if from_user is not None:
                await ChatbotWriteOperation.update_chatbot(
                    id=from_chatbot, add_conversation=True
                )  # Increment conversation count when user sends a message

            return created_message
        except ValueError as e:
            logger.warning(e)
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
        except Exception as e:
            logger.exception(f"Unexpected error when create message: {e}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e)
            )

    @staticmethod
    async def get_messages(
        page: int,
        page_size: int,
        id: UUID | None = None,
        chatbot_id: UUID | None = None,
        user_id: UUID | None = None,
        reply_to: UUID | None = None,
    ) -> GroupChatMessagePagination:
        """
        Retrieve group chat messages by various identifiers with pagination support.

        Args:
            page: int - page number (starting from 1)
            page_size: int - number of items per page
            id: UUID | None - specific message ID
            chatbot_id: UUID | None - filter by chatbot ID
            user_id: UUID | None - filter by user ID
            reply_to: UUID | None - filter by parent message ID

        Returns:
            GroupChatMessagePaginationView containing paginated messages and metadata.
        """
        try:
            message_data = await GroupMessageReadOperation.get_message_data(
                page=page,
                page_size=page_size,
                id=id if id else None,
                chatbot_id=chatbot_id if chatbot_id else None,
                user_id=user_id if user_id else None,
                reply_to=reply_to if reply_to else None,
            )
            return message_data
        except ResourceNotFound:
            message: str = "The message is not found!"
            logger.warning(message)
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=message)
        except ValueError as e:
            logger.warning(e)
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
        except Exception as e:
            logger.exception(f"Unexpected error when get message: {e}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e)
            )


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=models.MessageCreationOutput,
)
# TODO: Implement the other creation apis like this one, since depdencies do not work in request body
async def create_message(
    from_chatbot: ChatbotIdDep,
    from_user: UserIdDepOpt,
    reply_to: MessageIdDepOpt,
    message_input: models.MessageCreationInput,
):
    """
    Create a new group chat message.

    **Query Parameters:**
    - chatbot_id: string (UUID, required) - ID of the chatbot sending the message
    - user_id: string (UUID, optional) - ID of the user sending the message
    - message_id: string (UUID, optional) - ID of the message being replied to

    **Request Body:**
    - content: string (required) - Message content
    - metadata: object (optional) - Additional message metadata

    **Returns:**
    - id: string (UUID)
    - ...other message fields...
    """
    return await Processor.create_message(
        from_chatbot=from_chatbot,
        from_user=from_user,
        reply_to=reply_to,
        message_input=message_input,
    )


@router.get(
    "",
    status_code=status.HTTP_200_OK,
    response_model=models.MessageReadOutput,
)
async def get_messages(
    id: IdDepOpt,
    chatbot_id: ChatbotIdDepOpt,
    user_id: UserIdDepOpt,
    page: int = 1,
    page_size: int = 10,
):
    """
    Get group chat messages by various filters with pagination support.

    **Query Parameters:**
    - id: string (UUID, optional) - Filter by specific message ID
    - chatbot_id: string (UUID, optional) - Filter by chatbot ID
    - user_id: string (UUID, optional) - Filter by user ID
    - page: integer (optional, default 1) - Page number
    - page_size: integer (optional, default 10) - Number of items per page

    **Returns:**
    - total_messages: integer - Total number of messages matching the query
    - current_page: integer - Current page number
    - page_size: integer - Number of items per page
    - total_pages: integer - Total number of pages
    - has_next: boolean - Whether there are more pages
    - has_previous: boolean - Whether there are previous pages
    - messages: list of message objects
    """
    return await Processor.get_messages(
        id=id,
        chatbot_id=chatbot_id,
        user_id=user_id,
        page=page,
        page_size=page_size,
    )
