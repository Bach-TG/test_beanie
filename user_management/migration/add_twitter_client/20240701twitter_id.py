from datetime import datetime
from typing import Annotated, Any
from uuid import UUID, uuid4

import pymongo
from beanie import (
    Document,
    Indexed,
    Link,
    iterative_migration,
)
from pydantic import BaseModel, Field

from database.mongo.schema import (
    ChatbotContact,
    ChatbotFeatures,
    ChatbotScope,
    ChatbotSignalActionPair,
    ChatbotStatus,
    Client,
    get_current_utc_time,
)

# NOTE: This migration script will migrate the old twitter_token field in the Chatbot schema to a new TwitterIDs object in the NewChatbotSchema.


class TwitterIDs(BaseModel):
    twitter_client_id: str
    twitter_account_id: str


class Chatbot(Document):
    id: UUID = Field(default_factory=uuid4)  # pyright: ignore[reportIncompatibleVariableOverride]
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
    twitter_token: Annotated[str | None, Indexed(unique=True)]
    created_at: Annotated[datetime, Indexed()] = Field(
        default_factory=get_current_utc_time
    )
    last_updated_at: Annotated[datetime, Indexed()] = Field(
        default_factory=get_current_utc_time
    )
    metadata: dict[str, Any]

    class Settings:
        # Unique for telegram_token, twitter_token if not null
        indexes: list[Any] = [
            pymongo.IndexModel(
                ("telegram_token"),
                unique=True,
                partialFilterExpression={
                    "telegram_token": {"$type": "string"},
                },
            ),
            pymongo.IndexModel(
                ("twitter_token"),
                unique=True,
                partialFilterExpression={
                    "twitter_token": {"$type": "string"},
                },
            ),
        ]


class NewChatbotSchema(Document):
    id: UUID = Field(default_factory=uuid4)  # pyright: ignore[reportIncompatibleVariableOverride]
    uuid: Annotated[UUID, Indexed(unique=True)] = Field(default_factory=uuid4)
    from_client: Link[Client]
    number_of_users: int
    number_of_conversations: int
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

    class Settings:
        name: str = "Chatbot"  # NOTE: you have to set the name value in the `Settings` class to the name of your old collection in MongoDB, this is required for migrations
        # NOTE: if there are any indexes in the old collection they must be defined here as well
        indexes: list[Any] = [
            pymongo.IndexModel(
                ("telegram_token"),
                unique=True,
                partialFilterExpression={
                    "telegram_token": {"$type": "string"},
                },
            ),
            pymongo.IndexModel(
                ("twitter_ids.twitter_client_id"),
                unique=True,
                partialFilterExpression={
                    "twitter_ids.twitter_client_id": {"$type": "string"},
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


class Forward:
    @iterative_migration()
    async def new_twitter_id(
        self, input_document: Chatbot, output_document: NewChatbotSchema
    ):
        """Migrate the old Twitter ID to the new schema format, take the old Twitter token and create a new TwitterIDs object with None type"""
        ...


class Backward:
    @iterative_migration()
    async def twitter_id(
        self, input_document: NewChatbotSchema, output_document: Chatbot
    ):
        """
        Backward migration to restore the old Twitter token from the new schema format.

        Should be used with flag `--backward` in the beanie migration command.
        """
        output_document.twitter_token = (
            input_document.twitter_ids.twitter_client_id
            if input_document.twitter_ids
            else None
        )
