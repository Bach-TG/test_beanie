from typing import Any, final

from pydantic import BaseModel


class Metadata(BaseModel):
    name: str
    description: str


@final
class TagsMetadata:
    USER = Metadata(name="User", description="User management operations.")
    SESSION = Metadata(name="Session", description="Operations with session.")
    CONVERSATION = Metadata(
        name="Conversation", description="Operations with conversation."
    )
    CHATBOT = Metadata(name="Chatbot", description="Operations with chatbot.")
    API = Metadata(name="API", description="Operations with API of the chatbot.")
    CLIENT = Metadata(name="Client", description="Operations with client.")
    UTILITY = Metadata(
        name="Utility", description="Other operations used to verify, check, ..."
    )


class Configs:
    @staticmethod
    def get_user_tag():
        return TagsMetadata.USER.name

    @staticmethod
    def get_session_tag():
        return TagsMetadata.SESSION.name

    @staticmethod
    def get_conversation_tag():
        return TagsMetadata.CONVERSATION.name

    @staticmethod
    def get_chatbot_tag():
        return TagsMetadata.CHATBOT.name

    @staticmethod
    def get_api_tag():
        return TagsMetadata.API.name

    @staticmethod
    def get_client_tag():
        return TagsMetadata.CLIENT.name

    @staticmethod
    def get_utility_tag():
        return TagsMetadata.UTILITY.name

    @staticmethod
    def get_tags_metadata() -> list[dict[str, Any]]:
        tags_metadata = [
            TagsMetadata.USER.model_dump(),
            TagsMetadata.SESSION.model_dump(),
            TagsMetadata.CONVERSATION.model_dump(),
            TagsMetadata.CHATBOT.model_dump(),
            TagsMetadata.API.model_dump(),
            TagsMetadata.CLIENT.model_dump(),
            TagsMetadata.UTILITY.model_dump(),
        ]

        return tags_metadata
