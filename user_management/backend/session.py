import logging
from typing import Any
from uuid import UUID

from database.mongo.schema import Session, SessionPagination, SessionView
from hooks.error import ResourceNotFound

logger = logging.getLogger(__name__)


class WriteOperation:
    @staticmethod
    async def create_session(
        session_input: dict[str, Any],
    ) -> Session:
        new_session: Session = Session(**session_input)
        logger.info(f"Creating session with data: {new_session}")

        try:
            inserted_session: Session = await new_session.insert()
        except Exception as e:
            logger.exception(f"Error creating session: {e}")
            raise

        return inserted_session

    @staticmethod
    async def update_session(id: UUID, metadata: dict[str, Any]) -> None:
        found_session: Session | None = await Session.get(id)
        if found_session is None:
            raise ResourceNotFound(f"Session with ID {id} not found.")

        found_session.metadata = metadata

        logger.info(
            f"Updating session with ID {id} with queries: {found_session.get_changes()} "
        )

        try:
            _ = await found_session.save_changes()
        except Exception as e:
            logger.error(f"Error updating session: {e}")
            raise

    @staticmethod
    async def delete_session(id: UUID) -> None:
        deleted_session = await Session.find_one(Session.id == id).delete()
        if deleted_session is None:
            raise ResourceNotFound(f"Session with ID {id} not found.")


class ReadOperation:
    @staticmethod
    async def is_existed(id: UUID) -> bool:
        is_existed: bool = await Session.find(Session.id == id).exists()
        return is_existed

    @staticmethod
    async def get_session_data(
        page: int,
        page_size: int,
        id: UUID | None = None,
        user_id: UUID | None = None,
        chatbot_id: UUID | None = None,
    ) -> SessionPagination:
        """
        Retrieve session data with pagination support.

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
            - current_page: int - Current page number
            - page_size: int - Number of items per page
            - total_pages: int - Total number of pages
            - has_next: bool - Whether there are more pages after the current one
            - has_previous: bool - Whether there are pages before the current one

        Raises:
            ValueError: If no ID parameters are provided
            ResourceNotFound: If no sessions are found matching the criteria
        """
        if not id and not user_id and not chatbot_id:
            raise ValueError("At least one of the IDs should be provided")

        query_conditions: list[Any] = []
        if id is not None:
            query_conditions.append(Session.id == id)
        if user_id is not None:
            query_conditions.append(Session.from_user.id == user_id)  # pyright: ignore[reportUnknownMemberType, reportAttributeAccessIssue]
        if chatbot_id is not None:
            query_conditions.append(Session.from_chatbot.id == chatbot_id)  # pyright: ignore[reportUnknownMemberType, reportAttributeAccessIssue]

        # Pagination logic
        total_sessions: int = await Session.find(*query_conditions).count()
        skip: int = (page - 1) * page_size
        total_pages: int = (total_sessions + page_size - 1) // page_size
        found_sessions: list[SessionView] = []

        logger.info(f"Retrieving sessions with conditions: {query_conditions}")

        found_sessions.extend(
            await Session.find(*query_conditions)
            .sort("-created_at")
            .skip(skip)
            .project(SessionView)
            .limit(page_size)
            .to_list()
        )

        if not found_sessions:
            raise ResourceNotFound("No sessions found.")

        logger.info(f"Found {total_sessions} sessions!")
        return SessionPagination(
            total_sessions=total_sessions,
            current_page=page,
            page_size=page_size,
            total_pages=total_pages,
            sessions=found_sessions,
        )

    @staticmethod
    async def check_session_homogeneous(
        id: UUID, user_id: UUID, chatbot_id: UUID
    ) -> None:
        found_session: Session | None = await Session.find_one(
            Session.id == id,
            Session.from_user.id == user_id,  # pyright: ignore[reportUnknownArgumentType, reportUnknownMemberType, reportAttributeAccessIssue]
            Session.from_chatbot.id == chatbot_id,  # pyright: ignore[reportUnknownArgumentType, reportUnknownMemberType, reportAttributeAccessIssue]
        )
        if found_session is None:
            raise ResourceNotFound(
                f"Session with ID {id} not found for user {user_id} and chatbot {chatbot_id}."
            )
