from fastapi import APIRouter, Depends, status

from api import (
    models,
)
from api.config import Configs
from api.dependencies import (
    ClientIdDep,
    ClientIdDepOpt,
    IdDep,
    IdDepOpt,
    verify_api_key,
)
from api.routers.chatbots import Processor
from database.mongo.schema import (
    ChatbotStatus,
    ChatbotViewChoice,
)

router = APIRouter(
    prefix="/internal/chatbots",
    tags=[Configs.get_chatbot_tag()],
    dependencies=[Depends(verify_api_key)],
)


@router.post(
    "", status_code=status.HTTP_201_CREATED, response_model=models.ChatbotCreationOutput
)
async def create_chatbot(
    from_client: ClientIdDep,
    chatbot_input: models.ChatbotCreationInput,
):
    """
    Create a new chatbot.

    **Path Parameters:**
    - None

    **Query Parameters:**
    - from_client: string (required) - The client ID associated with the chatbot creation request.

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
    return await Processor.create_chatbot(from_client, chatbot_input)


@router.patch(
    "/{id}", status_code=status.HTTP_200_OK, response_model=models.PATCHResponse
)
async def update_chatbot(
    id: IdDep,
    chatbot_input: models.ChatbotUpdateInput,
):
    """
    Update an existing chatbot.

    **Path Parameter:**
    - id: string (UUID) - Chatbot ID

    **Request Body:**
    - enabled: boolean (optional)
    - status: string (optional)
    - name: string (optional)
    - scope: object (optional)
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
    return await Processor.update_chatbot(id, chatbot_input)


@router.get(
    "/active-telegram",
    status_code=status.HTTP_200_OK,
    response_model=models.ChatbotTelegramActiveOutput,
)
async def get_active_chatbot_telegram(page: int = 1, page_size: int = 10):
    """
    Retrieve active chatbots with Telegram integration.

    **Query Parameters:**
    - page: integer (optional, default 1) - Page number
    - page_size: integer (optional, default 10) - Number of items per page

    **Returns:**
    - Paginated list of active chatbots with Telegram integration
    """
    found_chatbots = await Processor.get_chatbots(
        view_choice=ChatbotViewChoice.TELEGRAM_ACTIVE,
        page=page,
        page_size=page_size,
        enabled=True,
        bot_status=ChatbotStatus.READY,
        filter_not_null_telegram=True,
    )
    return found_chatbots


@router.get(
    "", status_code=status.HTTP_200_OK, response_model=models.ChatbotPrivateReadOutput
)
async def get_chatbots_private(
    id: IdDepOpt,
    client_id: ClientIdDepOpt,
    telegram_token: str | None = None,
    twitter_client_id: str | None = None,
    twitter_account_id: str | None = None,
    page: int = 1,
    page_size: int = 10,
):
    """
    Retrieve chatbots with private access filtering.

    **Query Parameters:**
    - id: string (UUID, optional) - Filter by specific chatbot ID
    - client_id: string (UUID, optional) - Filter by specific client ID
    - telegram_token: string (optional) - Filter by specific telegram token
    - twitter_client_id: string (optional) - Filter by twitter_client_id
    - twitter_account_id: string (optional) - Filter by twitter_account_id
    - page: integer (optional, default 1) - Page number
    - page_size: integer (optional, default 10) - Number of items per page

    **Returns:**
    - Paginated list of chatbots matching the filters
    """
    found_chatbots = await Processor.get_chatbots(
        view_choice=ChatbotViewChoice.PRIVATE,
        page=page,
        page_size=page_size,
        id=id,
        client_id=client_id,
        telegram_token=telegram_token,
        twitter_client_id=twitter_client_id,
        twitter_account_id=twitter_account_id,
    )
    return found_chatbots


@router.delete("/{id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_chatbot(id: IdDep, client_id: ClientIdDep):
    """
    Delete a chatbot by ID.

    **Path Parameter:**
    - id: string (UUID) - Chatbot ID

    **Query Parameters:**
    - client_id: string (UUID) - Client ID that owns the chatbot

    **Returns:**
    - No content (204)
    """
    return await Processor.delete_chatbot(id, client_id)
