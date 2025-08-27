from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status

from api import (
    ChatbotReadOperation,
    ChatbotWriteOperation,
    ClientReadOperation,
    ConversationReadOperation,
    ConversationWriteOperation,
    logger,
    models,
)
from api.config import Configs
from api.dependencies import (
    ClientIdDep,
    IdDep,
    IdDepOpt,
    verify_access,
    verify_private_jwt_access_token,
)
from api.routers.utils import extract_client
from database.mongo.schema import (
    Chatbot,
    ChatbotPrivatePagination,
    ChatbotPublicPagination,
    ChatbotScope,
    ChatbotStatus,
    ChatbotTelegramActivePagination,
    ChatbotViewChoice,
)
from hooks.error import ResourceDuplication, ResourceNotFound

router = APIRouter(
    prefix="/chatbots",
    tags=[Configs.get_chatbot_tag()],
    dependencies=[Depends(verify_access)],
)


class Processor:
    """
    Processor class for chatbot-related operations.
    Provides static methods for creating, updating, retrieving, deleting, and checking chatbot existence.
    """

    @staticmethod
    async def create_chatbot(
        from_client: UUID, chatbot_input: models.ChatbotCreationInput
    ) -> Chatbot:
        """
        Create a new chatbot.

        Args:
            from_client: UUID (Client ID)
            chatbot_input: An object containing:
                - name: str
                - scope: object
                - contact: object
                - features: object
                - signals: object
                - tools_category: dict
                - bio: str
                - communication_style: str
                - personality: str
                - response_length: int | None
                - telegram_token: str | None
                - twitter_ids: object
                - metadata: dict

        Returns:
            The created chatbot object.
        """
        try:
            chatbot_to_create: dict[str, Any] = chatbot_input.model_dump()
            chatbot_to_create["from_client"] = from_client
            created_chatbot = await ChatbotWriteOperation.create_chatbot(
                chatbot_to_create
            )
            return created_chatbot
        except ValueError as e:
            logger.warning(e)
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
        except ResourceDuplication:
            message: str = "The Agent is already in use"
            logger.warning(message)
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=message)
        except ResourceNotFound as e:
            logger.warning(str(e))
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
        except Exception as e:
            logger.exception(f"Unexpected error when create chatbot: {e}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e)
            )

    @staticmethod
    async def update_chatbot(
        id: UUID, chatbot_input: models.ChatbotUpdateInput
    ) -> models.PATCHResponse:
        """
        Update an existing chatbot.

        Args:
            id: UUID (Chatbot ID)
            chatbot_input: Object with updatable fields.

        Returns:
            PATCHResponse with message and updated fields.
        """
        try:
            await ChatbotWriteOperation.update_chatbot(
                id=id,
                enabled=chatbot_input.enabled,
                status=chatbot_input.status,
                name=chatbot_input.name,
                contact=chatbot_input.contact,
                scope=chatbot_input.scope,
                bio=chatbot_input.bio,
                signals=chatbot_input.signals,
                personality=chatbot_input.personality,
                communication_style=chatbot_input.communication_style,
                response_length=chatbot_input.response_length,
                telegram_token=chatbot_input.telegram_token,
                twitter_ids=chatbot_input.twitter_ids,
                metadata=chatbot_input.metadata,
            )
            return models.PATCHResponse(
                message="Chatbot is updated successfully!",
                data=chatbot_input.model_dump(exclude_unset=True),
            )
        except ValueError as e:
            logger.warning(e)
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
        except ResourceDuplication:
            message: str = "The chatbot name is already in use"
            logger.warning(message)
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=message)
        except Exception as e:
            logger.exception(f"Unexpected error when update chatbot: {e}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e)
            )

    @staticmethod
    async def get_chatbots(
        view_choice: ChatbotViewChoice,
        page: int,
        page_size: int,
        id: UUID | None = None,
        client_id: UUID | None = None,
        telegram_token: str | None = None,
        twitter_client_id: str | None = None,
        twitter_account_id: str | None = None,
        name: str | None = None,
        enabled: bool | None = None,
        bot_status: ChatbotStatus | None = None,
        scope: ChatbotScope | None = None,
        fetch_links: bool = False,
        filter_not_null_telegram: bool = False,
        filter_not_null_twitter: bool = False,
    ) -> (
        ChatbotPublicPagination
        | ChatbotPrivatePagination
        | ChatbotTelegramActivePagination
    ):
        """
        Retrieve chatbots by various identifiers and filters with pagination support.

        Args:
            view_choice: ChatbotViewChoice enum - Determines the type of view/projection to use
            page: int - Page number to retrieve (starts at 1)
            page_size: int - Number of items per page
            id: Optional UUID to filter by chatbot ID.
            client_id: Optional UUID to filter by client ID.
            telegram_token: Optional string to filter by Telegram token.
            twitter_ids: Optional object to filter by Twitter token.
            name: Optional string to filter by chatbot name.
            enabled: Optional boolean to filter by chatbot enabled status.
            bot_status: Optional ChatbotStatus to filter by chatbot status.
            scope: Optional ChatbotScope to filter by chatbot scope.
            fetch_links: Boolean indicating whether to fetch related links.
            filter_not_null_telegram: Boolean to filter chatbots with non-null Telegram tokens.
            filter_not_null_twitter: Boolean to filter chatbots with non-null Twitter tokens.

        Returns:
            A pagination object containing chatbot data and pagination metadata based on the view_choice.

        Raises:
            HTTPException: If the chatbot is not found (404), invalid input is provided (400),
                           or an unexpected error occurs (500).
        """
        try:
            found_chatbots = await ChatbotReadOperation.get_chatbot_data(
                view_choice=view_choice,
                page=page,
                page_size=page_size,
                id=id,
                client_id=client_id,
                telegram_token=telegram_token,
                twitter_client_id=twitter_client_id,
                twitter_account_id=twitter_account_id,
                name=name,
                enabled=enabled,
                status=bot_status,
                scope=scope,
                fetch_links=fetch_links,
                filter_not_null_telegram=filter_not_null_telegram,
                filter_not_null_twitter=filter_not_null_twitter,
            )
            return found_chatbots
        except ResourceNotFound:
            message: str = "The Agent is not found!"
            logger.warning(message)
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=message)
        except ValueError as e:
            logger.warning(e)
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
        except Exception as e:
            logger.exception(f"Unexpected error while getting the Agent: {e}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e)
            )

    @staticmethod
    async def delete_chatbot(id: UUID, client_id: UUID) -> None:
        """
        Delete a chatbot and its related conversations if any.

        Args:
            id: UUID (Chatbot ID)
            client_id: UUID (Client ID)

        Returns:
            None
        """
        try:
            num_related_conversations: int = await ConversationReadOperation.count(
                chatbot_id=id
            )
            if num_related_conversations > 0:
                # Delete bottom up from the conversations
                await ConversationWriteOperation.delete_conversations(
                    chatbot_id=id, bottom_up_delete=True
                )
            else:
                # Delete the chatbot only because no conversations are found
                await ChatbotWriteOperation.delete_chatbot(id=id, client_id=client_id)
        except ValueError as e:
            logger.warning(e)
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
        except ResourceNotFound:
            message: str = "The Agent is not found!"
            logger.warning(message)
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=message)
        except Exception as e:
            logger.exception(f"Unexpected error when delete Agent: {e}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e)
            )

    @staticmethod
    async def is_existed(
        name: str | None,
        telegram_token: str | None,
        twitter_client_id: str | None = None,
        twitter_account_id: str | None = None,
    ) -> bool:
        """
        Check if a chatbot exists by name, telegram_token, or twitter_ids.

        Args:
            name: str | None
            telegram_token: str | None
            twitter_client_id: str | None
            twitter_account_id: str | None

        Returns:
            bool: True if exists, False otherwise.
        """
        try:
            existed = await ChatbotReadOperation.is_existed(
                name=name if name else None,
                telegram_token=telegram_token if telegram_token else None,
                twitter_client_id=twitter_client_id if twitter_client_id else None,
                twitter_account_id=twitter_account_id,
            )
            return existed
        except ValueError as e:
            logger.warning(e)
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
        except Exception as e:
            logger.exception(f"Unexpected error when getting Agent: {e}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e)
            )


@router.post(
    "", status_code=status.HTTP_201_CREATED, response_model=models.ChatbotCreationOutput
)
async def create_chatbot(
    from_client: ClientIdDep,
    chatbot_input: models.ChatbotCreationInput,
    current_client_jwt: Annotated[
        dict[str, Any], Depends(verify_private_jwt_access_token)
    ],
):
    """
    Create a new chatbot.

    **Query Parameters:**
    - from_client: string (UUID, required) - Client ID (must match JWT)

    **Request Body:**
    - name: string (required)
    - scope: object (required)
    - contact: object (required)
    - features: object (required)
    - signals: object (optional)
    - tools_category: object (optional)
    - bio: string (required)
    - communication_style: string (required)
    - personality: string (required)
    - response_length: integer (optional)
    - telegram_token: string (optional)
    - twitter_ids: object (optional)
    - metadata: object (optional)

    **Returns:**
    - id: string (UUID)
    - name: string
    - ...other chatbot fields...
    """
    # Verify the chatbot ownership
    client_identity_from_db = await ClientReadOperation.read_client_data(id=from_client)
    if extract_client(current_client_jwt) != client_identity_from_db.wallet:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="The client does not have permission to create this chatbot",
        )
    # Process the chatbot creation
    return await Processor.create_chatbot(from_client, chatbot_input)


@router.patch(
    "/{id}", status_code=status.HTTP_200_OK, response_model=models.PATCHResponse
)
async def update_chatbot(
    id: IdDep,
    chatbot_input: models.ChatbotUpdateInput,
    current_client_jwt: Annotated[
        dict[str, Any], Depends(verify_private_jwt_access_token)
    ],
):
    """
    Update an existing chatbot.

    **Path Parameter:**
    - id: string (UUID) - Chatbot ID

    **Request Body:**
    - enabled: boolean (optional)
    - status: string (optional)
    - name: string (optional)
    - contact: object (optional)
    - signals: object (optional)
    - tools_category: object (optional)
    - bio: string (optional)
    - personality: string (optional)
    - communication_style: string (optional)
    - response_length: integer (optional)
    - telegram_token: string (optional)
    - twitter_ids: object (optional)
    - metadata: object (optional)

    **Returns:**
    - message: string
    - data: object (fields that were updated)
    """
    # Verify the chatbot ownership
    is_owner = await ChatbotReadOperation.is_owned(
        id=id, client_wallet=extract_client(current_client_jwt)
    )
    if not is_owner:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="The client does not have permission to update this Agent",
        )

    # Process the chatbot update
    return await Processor.update_chatbot(id, chatbot_input)


@router.get(
    "",
    status_code=status.HTTP_200_OK,
    response_model=models.ChatbotPrivateReadOutput,
)
async def get_chatbots_private(
    current_client_jwt: Annotated[
        dict[str, Any], Depends(verify_private_jwt_access_token)
    ],
    id: IdDepOpt,
    telegram_token: str | None = None,
    twitter_account_id: str | None = None,
    twitter_client_id: str | None = None,
    page: int = 1,
    page_size: int = 10,
):
    """
    Retrieve chatbots for the current client with pagination support.

    **Query Parameters:**
    - id: string (UUID, optional) - Filter by specific chatbot ID
    - telegram_token: string (optional) - Filter by specific telegram token
    - twitter_account_id: string (optional) - Filter by specific Twitter account ID
    - twitter_client_id: string (optional) - Filter by specific Twitter client ID
    - page: integer (optional, default 1) - Page number
    - page_size: integer (optional, default 10) - Number of items per page

    **Returns:**
    - total_chatbots: integer - Total number of chatbots matching the query
    - current_page: integer - Current page number
    - page_size: integer - Number of items per page
    - total_pages: integer - Total number of pages
    - has_next: boolean - Whether there are more pages
    - has_previous: boolean - Whether there are previous pages
    - chatbots: list of chatbot objects
    """
    client_wallet = extract_client(current_client_jwt)
    try:
        client_from_db = await ClientReadOperation.read_client_data(
            wallet=client_wallet
        )
    except ResourceNotFound:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Client not found",
        )
    found_chatbots = await Processor.get_chatbots(
        view_choice=ChatbotViewChoice.PRIVATE,
        page=page,
        page_size=page_size,
        id=id,
        client_id=client_from_db.uuid,
        telegram_token=telegram_token,
        twitter_client_id=twitter_client_id,
        twitter_account_id=twitter_account_id,
    )
    return found_chatbots


@router.get(
    path="/public",
    status_code=status.HTTP_200_OK,
    response_model=models.ChatbotPublicReadOutput,
    dependencies=[Depends(verify_access)],
)
async def get_chatbots_public(id: IdDepOpt = None, page: int = 1, page_size: int = 10):
    """
    Retrieve public chatbots with pagination support.

    **Query Parameters:**
    - id: string (UUID, optional) - Filter by specific chatbot ID
    - page: integer (optional, default 1) - Page number
    - page_size: integer (optional, default 10) - Number of items per page

    **Returns:**
    - total_chatbots: integer - Total number of chatbots matching the query
    - current_page: integer - Current page number
    - page_size: integer - Number of items per page
    - total_pages: integer - Total number of pages
    - has_next: boolean - Whether there are more pages
    - has_previous: boolean - Whether there are previous pages
    - chatbots: list of chatbot objects
    """
    found_chatbots = await Processor.get_chatbots(
        view_choice=ChatbotViewChoice.PUBLIC,
        page=page,
        page_size=page_size,
        id=id,
        enabled=True,
        bot_status=ChatbotStatus.READY,
        scope=ChatbotScope.PUBLIC,
        fetch_links=True,
    )

    return found_chatbots


@router.delete("/{id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_chatbot(
    id: IdDep,
    current_client_jwt: Annotated[
        dict[str, Any], Depends(verify_private_jwt_access_token)
    ],
):
    """
    Delete a chatbot by ID.

    **Path Parameter:**
    - id: string (UUID) - Chatbot ID

    **Returns:**
    - None (204 No Content)
    """
    client_wallet = extract_client(current_client_jwt)
    # Verify the chatbot ownership
    is_owner = await ChatbotReadOperation.is_owned(id=id, client_wallet=client_wallet)
    if not is_owner:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="The client does not have permission to delete this Agent",
        )
    # Process the chatbot deletion
    client = await ClientReadOperation.read_client_data(wallet=client_wallet)
    await Processor.delete_chatbot(id, client.uuid)


@router.get("/utils/is-existed", status_code=status.HTTP_200_OK, response_model=bool)
async def is_existed(
    name: str | None = None,
    telegram_token: str | None = None,
    twitter_account_id: str | None = None,
    twitter_client_id: str | None = None,
):
    """
    Check if a chatbot exists by name, telegram_token, or twitter_client_id or twitter_account_id.

    **Query Parameters:**
    - name: string (optional)
    - telegram_token: string (optional)
    - twitter_client_id: string (optional)
    - twitter_account_id: string (optional)

    **Returns:**
    - true/false
    """
    return await Processor.is_existed(
        name,
        telegram_token,
        twitter_client_id,
        twitter_account_id,
    )
