from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status

from api import (
    ChatbotWriteOperation,
    ConversationReadOperation,
    ConversationWriteOperation,
    SessionReadOperation,
    logger,
    models,
)
from api.config import Configs
from api.dependencies import (
    ChatbotIdDep,
    ChatbotIdDepOpt,
    IdDepOpt,
    SessionIdDep,
    SessionIdDepOpt,
    UserIdDep,
    UserIdDepOpt,
    verify_access,
)
from database.mongo.schema import Conversation, ConversationPagination
from hooks.error import ResourceNotFound

router = APIRouter(
    prefix="/conversations",
    tags=[Configs.get_conversation_tag()],
    dependencies=[Depends(verify_access)],
)


class Processor:
    """
    Processor class for conversation-related operations.
    Provides static methods for creating and retrieving conversations.
    """

    @staticmethod
    async def create_conversation(
        from_chatbot: UUID,
        from_user: UUID,
        from_session: UUID,
        conversation_input: models.ConversationCreationInput,
    ) -> Conversation:
        """
        Create a new conversation.

        Args:
            from_chatbot: UUID of the chatbot
            from_user: UUID of the user
            from_session: UUID of the session
            conversation_input: An object containing:
                - from_platform: str
                - question: str
                - answer: str
                - metadata: dict

        Returns:
            The created conversation object.
        """
        try:
            _ = await SessionReadOperation.check_session_homogeneous(
                id=from_session,
                user_id=from_user,
                chatbot_id=from_chatbot,
            )
        except ResourceNotFound:
            message = "Wrong match of chatbot, user, or session"
            logger.warning(message)
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=message)

        conversation_to_create: dict[str, Any] = conversation_input.model_dump()
        conversation_to_create["from_chatbot"] = from_chatbot
        conversation_to_create["from_user"] = from_user
        conversation_to_create["from_session"] = from_session

        try:
            created_conversation = await ConversationWriteOperation.create_conversation(
                conversation_to_create
            )

            await ChatbotWriteOperation.update_chatbot(
                id=from_chatbot, add_conversation=True
            )  # Increment the conversation count for this chatbot

            return created_conversation
        except ValueError as e:
            logger.warning(e)
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
        except Exception as e:
            logger.exception(f"Unexpected error when create conversation: {e}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e)
            )

    @staticmethod
    async def get_conversation(
        page: int,
        page_size: int,
        id: UUID | None = None,
        chatbot_id: UUID | None = None,
        user_id: UUID | None = None,
        session_id: UUID | None = None,
    ) -> ConversationPagination:
        """
        Retrieve conversations by various identifiers.

        Args:
            id: UUID | None
            chatbot_id: UUID | None
            user_id: UUID | None
            session_id: UUID | None
            limit: int

        Returns:
            ConversationReadOutput containing a list of conversations.
        """
        try:
            conversation_data = await ConversationReadOperation.get_conversation_data(
                page=page,
                page_size=page_size,
                id=id if id else None,
                chatbot_id=chatbot_id if chatbot_id else None,
                user_id=user_id if user_id else None,
                session_id=session_id if session_id else None,
            )
            return conversation_data
        except ResourceNotFound:
            message: str = "The conversation is not found!"
            logger.warning(message)
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=message)
        except ValueError as e:
            logger.warning(e)
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
        except Exception as e:
            logger.exception(f"Unexpected error when get conversation: {e}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e)
            )


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=models.ConversationCreationOutput,
)
async def create_conversation(
    from_chatbot: ChatbotIdDep,
    from_user: UserIdDep,
    from_session: SessionIdDep,
    conversation_input: models.ConversationCreationInput,
):
    """
    Create a new conversation.

    **Path Parameters:**
    - from_chatbot: string (UUID, required) - ID of the chatbot
    - from_user: string (UUID, required) - ID of the user
    - from_session: string (UUID, required) - ID of the session

    **Request Body:**
    - from_platform: string (required) - Source platform of the conversation
    - question: string (required) - User's question
    - answer: string (required) - Chatbot's answer
    - metadata: object (optional) - Additional metadata

    **Returns:**
    - id: string (UUID)
    - ...other conversation fields...
    """
    return await Processor.create_conversation(
        from_chatbot, from_user, from_session, conversation_input=conversation_input
    )


# TODO: Not only this one, add the assert for page variables for all endpoints
@router.get(
    "",
    status_code=status.HTTP_200_OK,
    response_model=models.ConversationReadOutput,
)
async def get_conversations(
    id: IdDepOpt,
    chatbot_id: ChatbotIdDepOpt,
    user_id: UserIdDepOpt,
    session_id: SessionIdDepOpt,
    page: int = 1,
    page_size: int = 10,
):
    """
    Get conversations by various filters with pagination.

    **Query Parameters:**
    - id: string (UUID, optional) - Filter by conversation ID
    - chatbot_id: string (UUID, optional) - Filter by chatbot ID
    - user_id: string (UUID, optional) - Filter by user ID
    - session_id: string (UUID, optional) - Filter by session ID
    - page: integer (optional, default 1) - Page number
    - page_size: integer (optional, default 10) - Number of items per page

    **Returns:**
    Paginated conversation results with pagination metadata
    """
    return await Processor.get_conversation(
        id=id,
        chatbot_id=chatbot_id,
        user_id=user_id,
        session_id=session_id,
        page=page,
        page_size=page_size,
    )
