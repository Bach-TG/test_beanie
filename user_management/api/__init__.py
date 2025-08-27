import logging
from contextlib import asynccontextmanager

from beanie import init_beanie
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import (
    APIKeyHeader,
    HTTPBearer,
)
from opentelemetry.instrumentation.logging import LoggingInstrumentor

from api.config import Configs as APIConfig
from api.middleware import PrometheusMiddleware
from api.utils import EndpointFilter, setup_observability
from backend.chatbot import ReadOperation as ChatbotReadOperation
from backend.chatbot import WriteOperation as ChatbotWriteOperation
from backend.client import (
    ReadOperation as ClientReadOperation,
)
from backend.client import (
    WriteOperation as ClientWriteOperation,
)
from backend.conversation import ReadOperation as ConversationReadOperation
from backend.conversation import WriteOperation as ConversationWriteOperation
from backend.group_message import ReadOperation as GroupMessageReadOperation
from backend.group_message import WriteOperation as GroupMessageWriteOperation
from backend.session import (
    ReadOperation as SessionReadOperation,
)
from backend.session import (
    WriteOperation as SessionWriteOperation,
)
from backend.user import (
    ReadOperation as UserReadOperation,
)
from backend.user import (
    WriteOperation as UserWriteOperation,
)
from config.settings import app_config, auth_config, service_config
from database.mongo.schema import (
    Chatbot,
    Client,
    Conversation,
    GroupChatMessage,
    Session,
    User,
)

__all__ = [
    "UserReadOperation",
    "UserWriteOperation",
    "SessionReadOperation",
    "SessionWriteOperation",
    "ClientReadOperation",
    "ClientWriteOperation",
    "ConversationReadOperation",
    "ConversationWriteOperation",
    "ChatbotReadOperation",
    "ChatbotWriteOperation",
    "GroupMessageReadOperation",
    "GroupMessageWriteOperation",
]

API_BEARER_HEADER = HTTPBearer(auto_error=False)
API_KEY_HEADER = APIKeyHeader(name=auth_config.API_KEY_NAME, auto_error=False)


@asynccontextmanager
async def lifespan(app: FastAPI):  # pyright: ignore[reportUnusedParameter]
    """
    Lifespan context manager for FastAPI app.
    Initializes Beanie ODM with MongoDB and closes the connection on shutdown.
    """
    from clients import mongo_client

    await init_beanie(
        database=mongo_client.get_database(),
        document_models=[
            Session,
            User,
            Chatbot,
            Conversation,
            Client,
            GroupChatMessage,
        ],
        allow_index_dropping=False,
    )
    yield
    await mongo_client.close()


app = FastAPI(
    root_path=app_config.PROXY_ROOT_PATH,
    title=app_config.TITLE,
    description=app_config.DESCRIPTION,
    openapi_tags=APIConfig.get_tags_metadata(),
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=auth_config.ALLOW_ORIGINS if auth_config.ALLOW_ORIGINS else ["*"],
    allow_origin_regex=auth_config.ALLOW_ORIGINS_REGEX,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

if app_config.OBSERVABILITY:
    app.add_middleware(PrometheusMiddleware)
    # Set the OpenTelemetry observability up
    setup_observability(
        app=app, service_name=app_config.NAME, trace_endpoint=service_config.TEMPO_URL
    )

# Setup the instrumentator for stdlib, to synchronize the logging config
LoggingInstrumentor().instrument(set_logging_format=True)
logging.getLogger("uvicorn.access").addFilter(EndpointFilter())
logger = logging.getLogger(__name__)
