from datetime import datetime, timezone
from enum import Enum
from typing import Annotated, Any, overload
from uuid import UUID, uuid4

import pymongo
from beanie import (
    Document,
    Indexed,
    Insert,
    Link,
    ValidateOnSave,
    before_event,
)
from pydantic import BaseModel, Field, model_validator
from typing_extensions import Self

# NOTE: Beanie has a bug in `id` field type hinting
# pyright: reportIncompatibleVariableOverride = false


# --------------------------------
#  UTILITIES
# --------------------------------
def get_current_utc_time() -> datetime:
    return datetime.now(tz=timezone.utc)


@overload
def preprocess_wallet(wallet: str) -> str: ...


@overload
def preprocess_wallet(wallet: None) -> None: ...


def preprocess_wallet(wallet: str | None) -> str | None:
    if not wallet:
        return None
    if not wallet.startswith("0x"):
        raise ValueError(
            "Wallet address must start with 0x",
        )
    return wallet


class PaginationBase(BaseModel):
    """
    Base class for pagination views across the application.

    Provides common pagination fields and functionality that can be reused
    by different paginated view models.

    Fields:
    - current_page: int - Current page number
    - page_size: int - Number of items per page
    - total_pages: int - Total number of pages available
    - has_next: bool - Whether there are more pages after the current one
    - has_previous: bool - Whether there are pages before the current one
    """

    current_page: int
    page_size: int
    total_pages: int
    has_next: bool = False
    has_previous: bool = False

    @model_validator(mode="after")
    def check_page_around(self) -> Self:
        """
        Validates and updates the has_next and has_previous flags based on the current page
        and total pages.

        Returns:
            Self - The updated model instance
        """
        self.has_next = self.current_page < self.total_pages
        self.has_previous = self.current_page > 1

        return self


# --------------------------------
#  ENUMS
# --------------------------------
class ConversationSource(str, Enum):
    WEB = "web"
    TELEGRAM = "telegram"
    OTHER = "other"


class ChatbotStatus(str, Enum):
    COOKING = "Cooking"
    READY = "Ready"
    DISABLED = "Disabled"
    FAIL_UPDATE = "Failed"


class ChatbotScope(str, Enum):
    PUBLIC = "public"
    PRIVATE = "private"


class ChatbotViewChoice(str, Enum):
    """
    Enum defining different view options for retrieving chatbot information.

    Values:
    - PUBLIC: Used for public-facing views with limited information
    - PRIVATE: Used for authenticated users with full chatbot details
    - TELEGRAM_ACTIVE: Used for retrieving Telegram-enabled chatbots
    """

    PUBLIC = "public"
    PRIVATE = "private"
    TELEGRAM_ACTIVE = "telegram_active"


class ChatbotContact(BaseModel):
    website: str | None
    twitter: str | None
    telegram: str | None


class ChatbotFeatures(BaseModel):
    external_search: bool = True


class SignalActions(str, Enum):
    ALERT = "alert"


class ChatbotSignalActionPair(BaseModel):
    new_token_listing: SignalActions | None = None
    temporary_exit_from_token_pair: SignalActions | None = None
    lending_activity: SignalActions | None = None
    whale_farmed_pools: SignalActions | None = None
    anomalous_tokens: SignalActions | None = None


class TwitterIDs(BaseModel):
    twitter_client_id: str
    twitter_account_id: str


# --------------------------------
#  CLIENT
# --------------------------------


class Client(Document):
    id: UUID = Field(default_factory=uuid4)
    uuid: Annotated[UUID, Indexed(unique=True)] = Field(default_factory=uuid4)
    name: Annotated[str, Indexed(unique=True)]
    wallet: Annotated[str, Indexed(unique=True)]
    created_at: Annotated[datetime, Indexed()] = Field(
        default_factory=get_current_utc_time
    )
    last_updated_at: Annotated[datetime, Indexed()] = Field(
        default_factory=get_current_utc_time
    )
    metadata: dict[str, Any]

    @before_event(Insert)
    def synchronize_uuid(self) -> None:
        self.uuid = self.id

    @before_event(ValidateOnSave)
    def validate_wallet(self) -> None:
        self.wallet = preprocess_wallet(self.wallet)

    @before_event(ValidateOnSave)
    def update_last_updated_at(self) -> None:
        self.last_updated_at = get_current_utc_time()

    class Settings:
        validate_on_save: bool = True
        use_state_management: bool = True


class ClientView(BaseModel):
    uuid: UUID
    name: str
    wallet: str
    created_at: datetime
    last_updated_at: datetime
    metadata: dict[str, Any]


# --------------------------------
#  CHATBOT
# --------------------------------


class Chatbot(Document):
    id: UUID = Field(default_factory=uuid4)
    uuid: Annotated[UUID, Indexed(unique=True)] = Field(default_factory=uuid4)
    from_client: Link[Client]
    number_of_users: int = 0
    number_of_conversations: int = 0
    name: Annotated[str, Indexed(unique=True)]
    scope: Annotated[ChatbotScope, Indexed()]
    enabled: bool = True
    status: Annotated[ChatbotStatus, Indexed()] = Field(default=ChatbotStatus.COOKING)
    contact: ChatbotContact
    features: ChatbotFeatures
    signals: ChatbotSignalActionPair
    tools_category: dict[str, Any]
    bio: str
    personality: str
    communication_style: str
    response_length: int | None = Field(ge=70)
    telegram_token: Annotated[str | None, Indexed(unique=True)]
    twitter_ids: TwitterIDs | None = Field(default=None)
    created_at: Annotated[datetime, Indexed()] = Field(
        default_factory=get_current_utc_time
    )
    last_updated_at: Annotated[datetime, Indexed()] = Field(
        default_factory=get_current_utc_time
    )
    metadata: dict[str, Any]

    @before_event(Insert)
    def synchronize_uuid(self) -> None:
        self.uuid = self.id

    @before_event(ValidateOnSave)
    def update_last_updated_at(self) -> None:
        self.last_updated_at = get_current_utc_time()

    class Settings:
        validate_on_save: bool = True
        use_state_management: bool = True
        indexes: list[Any] = [
            pymongo.IndexModel(
                ("telegram_token"),
                unique=True,
                partialFilterExpression={
                    "telegram_token": {"$type": "string"},
                },
            ),
            pymongo.IndexModel(
                ("twitter_ids.twitter_account_id"),
                unique=True,
                partialFilterExpression={
                    "twitter_ids.twitter_account_id": {"$type": "string"},
                },
            ),
        ]


class ChatbotPrivateView(BaseModel):
    uuid: UUID
    name: str
    number_of_users: int
    number_of_conversations: int
    scope: ChatbotScope
    enabled: bool
    status: ChatbotStatus
    contact: ChatbotContact
    features: ChatbotFeatures
    signals: ChatbotSignalActionPair
    tools_category: dict[str, Any]
    bio: str
    personality: str
    communication_style: str
    response_length: int | None
    telegram_token: str | None
    twitter_ids: TwitterIDs | None
    created_at: datetime
    last_updated_at: datetime
    metadata: dict[str, Any]


class ChatbotPublicView(BaseModel):
    uuid: UUID
    from_client: dict[str, Any]
    name: str
    number_of_users: int
    number_of_conversations: int
    contact: ChatbotContact
    bio: str
    created_at: datetime
    metadata: dict[str, Any]

    class Settings:
        projection: dict[str, Any] = {
            "uuid": 1,
            "number_of_users": 1,
            "number_of_conversations": 1,
            "from_client": {"name": "$from_client.name", "id": "$from_client.uuid"},
            "name": 1,
            "contact": 1,
            "bio": 1,
            "created_at": 1,
            "metadata": 1,
        }


class ChatbotTelegramActiveView(BaseModel):
    uuid: UUID
    telegram_token: str


class ChatbotPublicPagination(PaginationBase):
    """
    Pagination model for public chatbot views.

    Contains both pagination metadata and the list of chatbots in the current page.
    """

    total_chatbots: int
    chatbots: list[ChatbotPublicView]


class ChatbotPrivatePagination(PaginationBase):
    """
    Pagination model for private chatbot views.

    Contains both pagination metadata and the list of chatbots in the current page.
    """

    total_chatbots: int
    chatbots: list[ChatbotPrivateView]


class ChatbotTelegramActivePagination(PaginationBase):
    """
    Pagination model for Telegram-active chatbot views.

    Contains both pagination metadata and the list of chatbots in the current page.
    """

    total_chatbots: int
    chatbots: list[ChatbotTelegramActiveView]


# --------------------------------
#  USER
# --------------------------------


class User(Document):
    id: UUID = Field(default_factory=uuid4)
    uuid: Annotated[UUID, Indexed(unique=True)] = Field(default_factory=uuid4)
    from_chatbot: Link[Chatbot]
    wallet: str | None
    telegram_id: str | None
    other_id: str | None
    created_at: Annotated[datetime, Indexed()] = Field(
        default_factory=get_current_utc_time
    )
    last_updated_at: Annotated[datetime, Indexed()] = Field(
        default_factory=get_current_utc_time
    )
    metadata: dict[str, Any]

    @before_event(Insert)
    def synchronize_uuid(self) -> None:
        self.uuid = self.id

    @before_event(ValidateOnSave)
    def validate_wallet(self) -> None:
        self.wallet = preprocess_wallet(self.wallet)

    @before_event(ValidateOnSave)
    def check_at_least_one_not_none(self) -> None:
        if self.wallet is None and self.telegram_id is None and self.other_id is None:
            raise ValueError(
                "At least one of wallet, telegram_id, or other_id must be provided"
            )

    @before_event(ValidateOnSave)
    def update_last_updated_at(self) -> None:
        self.last_updated_at = get_current_utc_time()

    class Settings:
        validate_on_save: bool = True
        use_state_management: bool = True
        # Unique for the combination of wallet, telegram_id, and other_id
        indexes: list[Any] = [
            pymongo.IndexModel(
                [("wallet"), ("from_chatbot")],
                unique=True,
                partialFilterExpression={
                    "wallet": {"$type": "string"},
                },
            ),
            pymongo.IndexModel(
                [("telegram_id"), ("from_chatbot")],
                unique=True,
                partialFilterExpression={
                    "telegram_id": {"$type": "string"},
                },
            ),
            pymongo.IndexModel(
                [("other_id"), ("from_chatbot")],
                unique=True,
                partialFilterExpression={
                    "other_id": {"$type": "string"},
                },
            ),
        ]


class UserView(BaseModel):
    uuid: UUID
    wallet: str | None
    telegram_id: str | None
    other_id: str | None
    from_chatbot: UUID
    created_at: datetime
    last_updated_at: datetime
    metadata: dict[str, Any]

    class Settings:
        projection: dict[str, str | int] = {
            "uuid": 1,
            "wallet": 1,
            "telegram_id": 1,
            "other_id": 1,
            "from_chatbot": "$from_chatbot.uuid",
            "created_at": 1,
            "last_updated_at": 1,
            "metadata": 1,
        }


# --------------------------------
#  SESSION
# --------------------------------


class Session(Document):
    id: UUID = Field(default_factory=uuid4)
    uuid: Annotated[UUID, Indexed(unique=True)] = Field(default_factory=uuid4)
    from_chatbot: Link[Chatbot]
    from_user: Link[User]
    title: Annotated[str, Indexed(index_type=pymongo.TEXT)]  # pyright: ignore[reportArgumentType]
    created_at: Annotated[datetime, Indexed()] = Field(
        default_factory=get_current_utc_time
    )
    last_updated_at: Annotated[datetime, Indexed()] = Field(
        default_factory=get_current_utc_time
    )
    metadata: dict[str, Any]

    @before_event(Insert)
    def synchronize_uuid(self) -> None:
        self.uuid = self.id

    @before_event(ValidateOnSave)
    def update_last_updated_at(self) -> None:
        self.last_updated_at = get_current_utc_time()

    class Settings:
        validate_on_save: bool = True
        use_state_management: bool = True


class SessionView(BaseModel):
    uuid: UUID
    title: str
    created_at: datetime
    last_updated_at: datetime
    metadata: dict[str, Any]


class SessionPagination(PaginationBase):
    """
    Model for paginated session results.
    Inherits pagination fields and functionality from PaginationBase.

    Fields:
    - total_sessions: int - Total number of sessions matching the query
    - sessions: list[SessionView] - The sessions on the current page

    Inherited Fields:
    - current_page: int - Current page number
    - page_size: int - Number of items per page
    - total_pages: int - Total number of pages available
    - has_next: bool - Whether there are more pages after the current one
    - has_previous: bool - Whether there are pages before the current one
    """

    total_sessions: int
    sessions: list[SessionView]


# --------------------------------
#  CONVERSATION
# --------------------------------


class Conversation(Document):
    id: UUID = Field(default_factory=uuid4)
    uuid: Annotated[UUID, Indexed(unique=True)] = Field(default_factory=uuid4)
    from_chatbot: Link[Chatbot]
    from_user: Link[User]
    from_session: Link[Session]
    from_platform: ConversationSource
    question: Annotated[str, Indexed(index_type=pymongo.TEXT)]  # pyright: ignore[reportArgumentType]
    answer: str
    created_at: Annotated[datetime, Indexed()] = Field(
        default_factory=get_current_utc_time
    )
    last_updated_at: Annotated[datetime, Indexed()] = Field(
        default_factory=get_current_utc_time
    )
    metadata: dict[str, Any]

    @before_event(Insert)
    def synchronize_uuid(self) -> None:
        self.uuid = self.id

    @before_event(ValidateOnSave)
    def update_last_updated_at(self) -> None:
        self.last_updated_at = get_current_utc_time()

    class Settings:
        validate_on_save: bool = True
        use_state_management: bool = True


class ConversationView(BaseModel):
    uuid: UUID
    question: str
    answer: str
    created_at: datetime
    last_updated_at: datetime
    metadata: dict[str, Any]


class ConversationPagination(PaginationBase):
    """
    Model for paginated conversation results.
    Inherits pagination fields and functionality from PaginationBase.

    Fields:
    - total_conversations: int - Total number of conversations matching the query
    - conversations: list[ConversationView] - The conversations on the current page

    Inherited Fields:
    - current_page: int - Current page number
    - page_size: int - Number of items per page
    - total_pages: int - Total number of pages available
    - has_next: bool - Whether there are more pages after the current one
    - has_previous: bool - Whether there are pages before the current one
    """

    total_conversations: int
    conversations: list[ConversationView]


# --------------------------------
#  GROUP CHAT CONVERSATION
# --------------------------------


class GroupChatMessage(Document):
    id: UUID = Field(default_factory=uuid4)
    uuid: Annotated[UUID, Indexed(unique=True)] = Field(default_factory=uuid4)
    from_chatbot: Annotated[Link[Chatbot], Indexed()]
    from_user: Link[User] | None
    reply_to: Link["GroupChatMessage"] | None
    message: str
    created_at: Annotated[datetime, Indexed()] = Field(
        default_factory=get_current_utc_time
    )
    last_updated_at: Annotated[datetime, Indexed()] = Field(
        default_factory=get_current_utc_time
    )
    metadata: dict[str, Any]

    @before_event(Insert)
    def synchronize_uuid(self) -> None:
        self.uuid = self.id

    @before_event(ValidateOnSave)
    def update_last_updated_at(self) -> None:
        self.last_updated_at = get_current_utc_time()

    class Settings:
        validate_on_save: bool = True
        use_state_management: bool = True


class GroupChatMessageView(BaseModel):
    uuid: UUID
    from_chatbot: UUID
    from_user: dict[str, Any] | None
    reply_to: UUID | None
    message: str
    created_at: datetime
    last_updated_at: datetime
    metadata: dict[str, Any]

    class Settings:
        projection: dict[str, Any] = {
            "uuid": 1,
            "from_chatbot": "$from_chatbot.uuid",
            "from_user": {
                "$cond": {
                    "if": {"$ne": ["$from_user", None]},
                    "then": {
                        "telegram_id": "$from_user.telegram_id",
                        "other_id": "$from_user.other_id",
                        "wallet": "$from_user.wallet",
                    },
                    "else": None,
                }
            },
            "reply_to": {"$ifNull": ["$reply_to.uuid", None]},
            "message": 1,
            "created_at": 1,
            "last_updated_at": 1,
            "metadata": 1,
        }


class GroupChatMessagePagination(PaginationBase):
    """
    Model for paginated group chat messages.
    Inherits pagination fields and functionality from PaginationBase.

    Fields:
    - total_messages: int - Total number of messages matching the query
    - messages: list[GroupChatMessageView] - The messages on the current page

    Inherited Fields:
    - current_page: int - Current page number
    - page_size: int - Number of items per page
    - total_pages: int - Total number of pages available
    - has_next: bool - Whether there are more pages after the current one
    - has_previous: bool - Whether there are pages before the current one
    """

    total_messages: int
    messages: list[GroupChatMessageView]
