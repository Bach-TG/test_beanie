from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status

from api import (
    SessionReadOperation,
    SessionWriteOperation,
    UserReadOperation,
    logger,
    models,
)
from api.config import Configs
from api.dependencies import (
    ChatbotIdDep,
    ChatbotIdDepOpt,
    IdDep,
    IdDepOpt,
    UserIdDep,
    UserIdDepOpt,
    verify_access,
)
from database.mongo.schema import Session, SessionPagination
from hooks.error import ResourceNotFound

router = APIRouter(
    prefix="/sessions",
    tags=[Configs.get_session_tag()],
    dependencies=[Depends(verify_access)],
)


class Processor:
    """
    Processor class for session-related operations.
    Provides static methods for creating, updating, retrieving, and deleting sessions.
    """

    @staticmethod
    async def create_session(
        from_chatbot: UUID,
        from_user: UUID,
        session_input: models.SessionCreationInput,
    ) -> Session:
        """
        Create a new session.

        Args:
            from_chatbot: UUID of the chatbot for the session
            from_user: UUID of the user for the session
            session_input: An object containing:
                - title: str
                - metadata: dict

        Returns:
            The created session object.
        """
        try:
            # Check the existence of the user and chatbot
            is_correct_user = await UserReadOperation.is_of_chatbot(
                from_user, from_chatbot
            )
            session_to_create: dict[str, Any] = session_input.model_dump()
            session_to_create["from_chatbot"] = from_chatbot
            session_to_create["from_user"] = from_user

            if not is_correct_user:
                raise ValueError(
                    "User does not belong to the specified Agent",
                )

            created_session = await SessionWriteOperation.create_session(
                session_to_create,
            )
            return created_session
        except ValueError as e:
            logger.warning(e)
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
        except Exception as e:
            logger.exception(f"Unexpected error when create session: {e}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e)
            )

    @staticmethod
    async def update_session(
        id: UUID, session_input: models.SessionUpdateInput
    ) -> models.PATCHResponse:
        """
        Update an existing session.

        Args:
            id: UUID (Session ID)
            session_input: Object with updatable fields.

        Returns:
            PATCHResponse with message and updated fields.
        """
        try:
            await SessionWriteOperation.update_session(
                id=id,
                metadata=session_input.metadata,
            )
            return models.PATCHResponse(
                message="Session is updated",
                data=session_input.model_dump(exclude_unset=True),
            )
        except ValueError as e:
            logger.warning(e)
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
        except ResourceNotFound as e:
            logger.warning(str(e))
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
        except Exception as e:
            logger.exception(f"Unexpected error while updating session : {e}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e)
            )

    @staticmethod
    async def get_session(
        page: int,
        page_size: int,
        id: UUID | None = None,
        user_id: UUID | None = None,
        chatbot_id: UUID | None = None,
    ) -> SessionPagination:
        """
        Retrieve sessions by various identifiers with pagination support.

        Args:
            page: int - The page number to retrieve
            page_size: int - Number of items per page
            id: UUID | None - Session ID (optional)
            user_id: UUID | None - User ID (optional)
            chatbot_id: UUID | None - Chatbot ID (optional)

        Returns:
            SessionPagination object containing:
            - total_sessions: int - Total number of sessions available
            - sessions: list[SessionView] - Sessions on the current page
            - pagination metadata (current_page, page_size, total_pages, etc.)
        """
        if not id and not user_id and not chatbot_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="At least one of the IDs should be provided",
            )
        try:
            session_data = await SessionReadOperation.get_session_data(
                page=page,
                page_size=page_size,
                id=id if id else None,
                chatbot_id=chatbot_id if chatbot_id else None,
                user_id=user_id if user_id else None,
            )
            return session_data
        except ResourceNotFound as e:
            logger.warning(str(e))
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
        except ValueError as e:
            logger.warning(e)
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
        except Exception as e:
            logger.exception(f"Unexpected error when get session: {e}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e)
            )

    @staticmethod
    async def delete_session(id: UUID) -> None:
        """
        Delete a session by ID.

        Args:
            id: UUID (Session ID)

        Returns:
            None
        """
        try:
            await SessionWriteOperation.delete_session(id=id)
        except ValueError as e:
            logger.warning(e)
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
        except ResourceNotFound as e:
            logger.warning(str(e))
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
        except Exception as e:
            logger.exception(f"Unexpected error when delete session: {e}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e)
            )


@router.post(
    "", status_code=status.HTTP_201_CREATED, response_model=models.SessionCreationOutput
)
async def create_session(
    from_chatbot: ChatbotIdDep,
    from_user: UserIdDep,
    session_input: models.SessionCreationInput,
):
    """
    Create a new session.

    **Query Parameters:**
    - from_chatbot: string (UUID, required) - Chatbot ID
    - from_user: string (UUID, required) - User ID

    **Request Body:**
    - title: string (required)
    - metadata: object (optional)

    **Returns:**
    - id: string (UUID)
    - ...other session fields...
    """
    return await Processor.create_session(from_chatbot, from_user, session_input)


@router.patch(
    "/{id}", status_code=status.HTTP_200_OK, response_model=models.PATCHResponse
)
async def update_session(
    id: IdDep,
    session_input: models.SessionUpdateInput,
):
    """
    Update an existing session.

    **Path Parameter:**
    - id: string (UUID) - Session ID

    **Request Body:**
    - metadata: object (required)

    **Returns:**
    - message: string
    - data: object (fields that were updated)
    """
    return await Processor.update_session(id, session_input)


@router.get("", status_code=status.HTTP_200_OK, response_model=models.SessionReadOutput)
async def get_session(
    id: IdDepOpt,
    from_chatbot: ChatbotIdDepOpt,
    from_user: UserIdDepOpt,
    page: int = 1,
    page_size: int = 10,
):
    """
    Get sessions by various filters with pagination.

    **Query Parameters:**
    - id: string (UUID, optional)
    - from_chatbot: string (UUID, optional)
    - from_user: string (UUID, optional)
    - page: integer (default=1) - Page number to retrieve
    - page_size: integer (default=10) - Number of items per page

    **Returns:**
    - total_sessions: integer - Total number of available sessions
    - sessions: list of session objects on the current page
    - current_page: integer - Current page number
    - page_size: integer - Number of items per page
    - total_pages: integer - Total number of pages
    - has_next: boolean - Whether there are more pages after the current one
    - has_previous: boolean - Whether there are pages before the current one
    """
    return await Processor.get_session(
        id=id,
        user_id=from_user,
        chatbot_id=from_chatbot,
        page=page,
        page_size=page_size,
    )


@router.delete("/{id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_session(id: IdDep):
    """
    Delete a session by ID.

    **Path Parameter:**
    - id: string (UUID) - Session ID

    **Returns:**
    - None (204 No Content)
    """
    return await Processor.delete_session(id)
