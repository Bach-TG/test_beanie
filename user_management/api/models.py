from enum import Enum
from typing import Any
from uuid import UUID, uuid4

from beanie import Link
from fastapi import HTTPException, status
from pydantic import BaseModel, Field, model_validator
from typing_extensions import Self

from database.mongo.schema import (
    Chatbot,
    ChatbotContact,
    ChatbotFeatures,
    ChatbotPrivatePagination,
    ChatbotPublicPagination,
    ChatbotScope,
    ChatbotSignalActionPair,
    ChatbotStatus,
    ChatbotTelegramActivePagination,
    Client,
    ClientView,
    Conversation,
    ConversationPagination,
    ConversationSource,
    GroupChatMessage,
    GroupChatMessagePagination,
    Session,
    SessionPagination,
    TwitterIDs,
    User,
    UserView,
)


def check_at_least_one_not_none(values: dict[str, Any]) -> dict[str, Any]:
    """
    Utility function to ensure at least one field is not None in a dict.
    Raises HTTP 400 if all values are None.
    """
    if all(value is None for value in values.values()):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="At least one field should be provided",
        )
    return values


class UpdateInput(BaseModel):
    """
    Base class for update input models.
    Ensures at least one field is provided for update.
    """

    @model_validator(mode="before")
    def check_at_least_one_not_none(cls, values: dict[str, Any]) -> dict[str, Any]:
        return check_at_least_one_not_none(values)


# --------------------------------
# AUTHORIZATION
# --------------------------------
class AuthToken(BaseModel):
    """
    Schema for authentication token response.

    Fields:
    - access_token: string (JWT token)
    - token_type: string (default: "bearer")
    """

    access_token: str
    token_type: str = "bearer"  # Currently only bearer token is supported


class WalletSignatureRequest(BaseModel):
    """
    Request schema for wallet signature nonce generation.

    Fields:
    - address: str (wallet address)
    - message: str (message to be signed)
    - nonce_placeholder: str (placeholder for the nonce in the message)
    """

    address: str
    message: str
    nonce_placeholder: str


class WalletSignatureVerify(BaseModel):
    """
    Request schema for wallet signature verification.

    Fields:
    - address: string (wallet address)
    - signature: string (signed message)
    """

    address: str
    signature: str


class JWTScope(str, Enum):
    """
    Enum for JWT scope.
    - PRIVATE: for authenticated users
    - PUBLIC: for guests
    """

    PRIVATE = "private"
    PUBLIC = "public"


class JWTPayload(BaseModel):
    """
    JWT payload schema.

    Fields:
    - sub: string (subject, e.g., wallet address or guest id)
    - scope: string ("private" or "public")
    """

    sub: str
    scope: JWTScope


# --------------------------------
# CLIENT
# --------------------------------


class ClientCreationInput(BaseModel):
    """
    Request schema for creating a client.

    Fields:
    - name: string (required)
    - wallet: string (required)
    - metadata: object (optional)
    """

    name: str = Field(..., description="Name of the client")
    wallet: str = Field(..., description="Wallet address of the client")
    metadata: dict[str, Any] = Field(
        default_factory=dict, description="Metadata for the client"
    )


class ClientCreationOutput(Client):
    """
    Response schema for client creation.

    Fields:
    - id: string (UUID)
    - ...other client fields...
    """

    id: UUID = Field(default_factory=uuid4, alias="uuid")  # Use normal `id` instead


class ClientUpdateInput(UpdateInput):
    """
    Request schema for updating a client.

    Fields:
    - name: string (optional)
    - metadata: object (optional)
    """

    name: str | None = None
    metadata: dict[str, Any] | None = None


class ClientReadOutput(ClientView):
    """
    Response schema for reading a client.

    Fields:
    - uuid: string (UUID)
    - ...other client fields...
    """

    uuid: UUID


# --------------------------------
# CHATBOT
# --------------------------------


class ChatbotCreationInput(BaseModel):
    """
    Request schema for creating a chatbot.

    Fields:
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
    - twitter_ids: TwitterIDs (optional)
    - metadata: object (optional)
    """

    name: str
    scope: ChatbotScope
    contact: ChatbotContact
    features: ChatbotFeatures
    signals: ChatbotSignalActionPair
    tools_category: dict[str, Any] = {}
    bio: str
    communication_style: str
    personality: str
    response_length: int | None = None
    telegram_token: str | None = None
    twitter_ids: TwitterIDs | None = None
    metadata: dict[str, Any] = {}


class ChatbotCreationOutput(Chatbot):
    """
    Response schema for chatbot creation.

    Fields:
    - id: string (UUID)
    - ...other chatbot fields...
    """

    id: UUID = Field(default_factory=uuid4, alias="uuid")
    from_client: Link[Client] = Field(exclude=True)


class ChatbotUpdateInput(UpdateInput):
    """
    Request schema for updating a chatbot.

    Fields:
    - enabled: boolean (optional)
    - status: string (optional)
    - name: string (optional)
    - contact: object (optional)
    - scope: object (optional)
    - signals: object (optional)
    - tools_category: object (optional)
    - bio: string (optional)
    - personality: string (optional)
    - communication_style: string (optional)
    - response_length: integer (optional)
    - telegram_token: string (optional)
    - twitter_ids: object (optional)
    - metadata: object (optional)
    """

    enabled: bool | None = None
    status: ChatbotStatus | None = None
    name: str | None = None
    contact: ChatbotContact | None = None
    scope: ChatbotScope | None = None
    signals: ChatbotSignalActionPair | None = None
    tools_category: dict[str, Any] | None = None
    bio: str | None = None
    personality: str | None = None
    communication_style: str | None = None
    response_length: int | None = None
    telegram_token: str | None = None
    twitter_ids: TwitterIDs | None = None
    metadata: dict[str, Any] | None = None


class ChatbotPrivateReadOutput(ChatbotPrivatePagination): ...


class ChatbotPublicReadOutput(ChatbotPublicPagination): ...


class ChatbotTelegramActiveOutput(ChatbotTelegramActivePagination): ...


# --------------------------------
# USER
# --------------------------------
class UserCreationInput(BaseModel):
    """
    Request schema for creating a user.

    Fields:
    - wallet: string (optional)
    - telegram_id: string (optional)
    - other_id: string (optional)
    - metadata: object (optional)
    """

    wallet: str | None = None
    telegram_id: str | None = None
    other_id: str | None = None
    metadata: dict[str, Any] = {}


class UserCreationOutput(User):
    """
    Response schema for user creation.

    Fields:
    - id: string (UUID)
    - ...other user fields...
    """

    id: UUID = Field(default_factory=uuid4, alias="uuid")
    from_chatbot: Link[Chatbot] = Field(exclude=True)


class UserReadOutput(BaseModel):
    """
    Response schema for reading users.

    Fields:
    - number_of_users: integer
    - users: list of user objects
    """

    number_of_users: int = 0
    users: list[UserView]

    @model_validator(mode="after")
    def count_chatbots(self) -> Self:
        self.number_of_users = len(self.users)
        return self


class UserUpdateInput(UpdateInput):
    """
    Request schema for updating a user.

    Fields:
    - wallet: string (optional)
    - telegram_id: string (optional)
    - other_id: string (optional)
    - metadata: object (optional)
    """

    wallet: str | None = None
    telegram_id: str | None = None
    other_id: str | None = None
    metadata: dict[str, Any] | None = None


# --------------------------------
# SESSION
# --------------------------------


class SessionCreationInput(BaseModel):
    """
    Request schema for creating a session.

    Fields:
    - title: string (required)
    - metadata: object (optional)
    """

    title: str
    metadata: dict[str, Any] = {}


class SessionCreationOutput(Session):
    """
    Response schema for session creation.

    Fields:
    - id: string (UUID)
    - ...other session fields...
    """

    id: UUID = Field(default_factory=uuid4, alias="uuid")
    from_chatbot: Link[Chatbot] = Field(exclude=True)
    from_user: Link[User] = Field(exclude=True)


class SessionUpdateInput(UpdateInput):
    """
    Request schema for updating a session.

    Fields:
    - metadata: object (required)
    """

    metadata: dict[str, Any]


class SessionReadOutput(SessionPagination): ...


# --------------------------------
# CONVERSATION
# --------------------------------


class ConversationCreationInput(BaseModel):
    """
    Request schema for creating a conversation.

    Fields:
    - from_platform: string (required)
    - question: string (required)
    - answer: string (required)
    - metadata: object (optional)
    """

    from_platform: ConversationSource
    question: str
    answer: str
    metadata: dict[str, Any] = {}


class ConversationCreationOutput(Conversation):
    """
    Response schema for conversation creation.

    Fields:
    - id: string (UUID)
    - ...other conversation fields...
    """

    id: UUID = Field(default_factory=uuid4, alias="uuid")
    from_chatbot: Link[Chatbot] = Field(exclude=True)
    from_user: Link[User] = Field(exclude=True)
    from_session: Link[Session] = Field(exclude=True)


class ConversationReadOutput(ConversationPagination):
    """
    Response schema for reading conversations with pagination.
    Inherits from ConversationPagination to provide paginated results.

    Fields:
    - total_conversations: integer - total number of conversations available
    - conversations: list of ConversationView objects

    Inherited Fields from PaginationBase:
    - current_page: integer - current page number
    - page_size: integer - number of items per page
    - total_pages: integer - total number of pages
    - has_next: boolean - whether there are more pages after the current one
    - has_previous: boolean - whether there are pages before the current one
    """

    ...


# --------------------------------
# MESSAGE
# --------------------------------


class MessageCreationInput(BaseModel):
    """
    Request schema for creating a message.

    Fields:
    - message: string (required)
    - metadata: object (optional)
    """

    message: str
    metadata: dict[str, Any] = {}


class MessageCreationOutput(GroupChatMessage):
    """
    Response schema for message creation.

    Fields:
    - id: string (UUID)
    - ...other message fields...
    """

    id: UUID = Field(default_factory=uuid4, alias="uuid")
    from_chatbot: Link[Chatbot] = Field(exclude=True)
    from_user: Link[User] | None = Field(exclude=True)
    reply_to: Link[GroupChatMessage] | None = Field(exclude=True)


class MessageReadOutput(GroupChatMessagePagination):
    """
    Response schema for reading messages.
    Inherits from GroupChatMessagePaginationView to provide pagination functionality.

    Fields:
    - total_messages: integer - total number of messages available
    - messages: list of GroupChatMessageView objects

    Inherited Fields from PaginationBase:
    - current_page: integer - current page number
    - page_size: integer - number of items per page
    - total_pages: integer - total number of pages
    - has_next: boolean - whether there are more pages after the current one
    - has_previous: boolean - whether there are pages before the current one
    """

    ...


class PATCHResponse(BaseModel):
    """
    Generic PATCH response schema.

    Fields:
    - message: string
    - data: object (fields that were updated)
    """

    message: str
    data: dict[str, Any] | None
