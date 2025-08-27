from datetime import datetime, timedelta, timezone
from typing import Annotated, Any, Literal, overload
from uuid import UUID

import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials
from jwt.exceptions import (
    ExpiredSignatureError,
    InvalidSignatureError,
    InvalidTokenError,
)

from api import (
    API_BEARER_HEADER,
    API_KEY_HEADER,
)
from backend.chatbot import ReadOperation as ChatbotReadOperation
from backend.client import ReadOperation as ClientReadOperation
from backend.group_message import ReadOperation as GroupMessageReadOperation
from backend.session import ReadOperation as SessionReadOperation
from backend.user import ReadOperation as UserReadOperation
from config.settings import auth_config

DEPENDENCY_KEY_HEADER = Depends(API_KEY_HEADER)
DEPENDENCY_BEARER_HEADER = Depends(API_BEARER_HEADER)


def verify_api_key(key: Annotated[str | None, DEPENDENCY_KEY_HEADER]) -> bool:
    """
    Verify the API key from the request header.

    Args:
        key: API key string

    Returns:
        True if valid, False otherwise.
    """
    if key is not None and key == auth_config.API_KEY_VALUE:
        return True
    else:
        return False


async def verify_access(
    request: Request,
    key: Annotated[str | None, DEPENDENCY_KEY_HEADER],
    credentials: Annotated[
        HTTPAuthorizationCredentials | None, DEPENDENCY_BEARER_HEADER
    ],
) -> None:
    """
    Dependency to verify access using API key, JWT, or allowed IP.

    Raises:
        HTTPException 401 if not authorized.
    """
    if request.client is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials",
        )

    client_ip = request.client.host
    if auth_config.ALLOWED_IPS:
        if client_ip in auth_config.ALLOWED_IPS:
            return

    key_validated: bool = verify_api_key(key)
    token_validated: bool

    if credentials is not None:
        public_jwt_data: dict[str, Any] | None = extract_jwt_access_token(
            credentials.credentials, "public"
        )
        private_jwt_data: dict[str, Any] | None = extract_jwt_access_token(
            credentials.credentials, "private"
        )
        if public_jwt_data is not None or private_jwt_data is not None:
            token_validated = True
        else:
            token_validated = False
    else:
        token_validated = False

    if not key_validated and not token_validated:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials",
        )


def create_jwt_access_token(
    for_api: Literal["public", "private"],
    data: dict[str, Any],
) -> str:
    """
    Create a JWT access token.

    Args:
        for_api: "public" or "private"
        data: dict payload

    Returns:
        Encoded JWT string.
    """
    to_encode: dict[str, Any] = data.copy()
    secret_key: str
    algorithm: str
    expires_delta: timedelta

    if for_api == "public":
        secret_key = auth_config.JWT_PUBLIC_SECRET_KEY
        algorithm = auth_config.JWT_PUBLIC_ALGORITHM
        expires_delta = timedelta(minutes=auth_config.JWT_PUBLIC_EXPIRES_MINUTES)
    elif for_api == "private":
        secret_key = auth_config.JWT_PRIVATE_SECRET_KEY
        algorithm = auth_config.JWT_PRIVATE_ALGORITHM
        expires_delta = timedelta(minutes=auth_config.JWT_PRIVATE_EXPIRES_MINUTES)

    expire: datetime = datetime.now(timezone.utc) + expires_delta
    to_encode.update({"exp": expire})

    encoded_jwt = jwt.encode(to_encode, secret_key, algorithm=algorithm)

    return encoded_jwt


def extract_jwt_access_token(
    token: str,
    for_api: Literal["public", "private"],
) -> dict[str, Any] | None:
    """
    Decode and validate a JWT access token.

    Args:
        token: JWT string
        for_api: "public" or "private"

    Returns:
        Decoded payload dict or None if invalid.
    """
    secret_key: str
    algorithm: str

    if for_api == "public":
        secret_key = auth_config.JWT_PUBLIC_SECRET_KEY
        algorithm = auth_config.JWT_PUBLIC_ALGORITHM
    elif for_api == "private":
        secret_key = auth_config.JWT_PRIVATE_SECRET_KEY
        algorithm = auth_config.JWT_PRIVATE_ALGORITHM

    try:
        payload: dict[str, Any] = jwt.decode(token, secret_key, algorithms=[algorithm])
        return payload
    except (InvalidTokenError, ExpiredSignatureError, InvalidSignatureError):
        return None


async def verify_private_jwt_access_token(
    credentials: Annotated[HTTPAuthorizationCredentials, DEPENDENCY_BEARER_HEADER],
) -> dict[str, Any]:
    """
    Dependency to verify a private JWT access token.

    Returns:
        Decoded JWT payload.

    Raises:
        HTTPException 401 if invalid.
    """
    # NOTE: Ignore 2 errors here because the JWT can be None from the client call
    if credentials is None:  # pyright: ignore[reportUnnecessaryComparison]
        raise HTTPException(  # pyright: ignore[reportUnreachable]
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials",
        )
    jwt_data: dict[str, Any] | None = extract_jwt_access_token(
        credentials.credentials, "private"
    )
    if jwt_data is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials",
        )
    return jwt_data


@overload
def convert_id_to_uuid(id: str) -> UUID: ...


@overload
def convert_id_to_uuid(id: str | None) -> UUID | None: ...


def convert_id_to_uuid(id: str | None) -> UUID | None:
    """
    Convert a string to UUID, or return None if input is None.

    Args:
        id: String ID to convert to UUID or None

    Returns:
        UUID representation of the ID or None if input is None

    Raises:
        HTTPException 400 if invalid UUID format
    """
    if id is None:
        return None

    id = id.lower()
    try:
        return UUID(id)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid UUID format",
        )


async def process_id(id: str) -> UUID:
    """
    Dependency to process a required ID parameter as UUID.

    Args:
        id: String ID to convert to UUID

    Returns:
        UUID representation of the ID

    Raises:
        HTTPException 400 if invalid UUID format
    """
    return convert_id_to_uuid(id)


async def process_id_opt(id: str | None = None) -> UUID | None:
    """
    Dependency to process an optional ID parameter as UUID.

    Args:
        id: Optional string ID to convert to UUID

    Returns:
        UUID representation of the ID or None if input is None

    Raises:
        HTTPException 400 if invalid UUID format
    """
    return convert_id_to_uuid(id)


@overload
async def process_client(client_id: str) -> UUID: ...


@overload
async def process_client(client_id: str | None = None) -> UUID | None: ...


async def process_client(client_id: str | None = None) -> UUID | None:
    """
    Dependency to process a client_id parameter as UUID.
    Validates that the client exists in the database.

    Args:
        client_id: String client ID or None

    Returns:
        UUID representation of the client ID or None

    Raises:
        HTTPException 404 if client not found
        HTTPException 400 if invalid UUID format
    """
    client_uuid = convert_id_to_uuid(client_id)
    if client_uuid is not None:
        is_existed = await ClientReadOperation.is_existed(client_uuid)
        if not is_existed:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Client with ID {client_id} not found.",
            )
    return client_uuid


async def process_client_id_opt(client_id: str | None = None) -> UUID | None:
    """
    Dependency to process an optional client_id parameter as UUID.
    Delegates to process_client for validation.

    Args:
        client_id: Optional string client ID to validate

    Returns:
        UUID representation of client ID or None if input is None

    Raises:
        HTTPException 404 if client not found
        HTTPException 400 if invalid UUID format
    """
    return await process_client(client_id)


async def process_client_id(client_id: str) -> UUID:
    """
    Dependency to process a required client_id parameter as UUID.
    Delegates to process_client for validation.

    Args:
        client_id: String client ID to validate

    Returns:
        UUID representation of client ID

    Raises:
        HTTPException 404 if client not found
        HTTPException 400 if invalid UUID format
    """
    return await process_client(client_id)


@overload
async def process_chatbot(chatbot_id: str) -> UUID: ...


@overload
async def process_chatbot(chatbot_id: str | None) -> UUID | None: ...


async def process_chatbot(chatbot_id: str | None) -> UUID | None:
    """
    Dependency to process a chatbot_id parameter as UUID.
    Validates that the chatbot exists in the database.

    Args:
        chatbot_id: String chatbot ID or None

    Returns:
        UUID representation of the chatbot ID or None

    Raises:
        HTTPException 404 if chatbot not found
        HTTPException 400 if invalid UUID format
    """
    chatbot_uuid = convert_id_to_uuid(chatbot_id)

    if chatbot_uuid is not None:
        is_existed = await ChatbotReadOperation.is_existed(chatbot_uuid)
        if not is_existed:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Chatbot with ID {chatbot_id} not found.",
            )
    return convert_id_to_uuid(chatbot_id)


async def process_chatbot_id(chatbot_id: str) -> UUID:
    """
    Dependency to process a required chatbot_id parameter as UUID.
    Delegates to process_chatbot for validation.

    Args:
        chatbot_id: String chatbot ID to validate

    Returns:
        UUID representation of chatbot ID

    Raises:
        HTTPException 404 if chatbot not found
        HTTPException 400 if invalid UUID format
    """
    return await process_chatbot(chatbot_id)


async def process_chatbot_id_opt(chatbot_id: str | None = None) -> UUID | None:
    """
    Dependency to process an optional chatbot_id parameter as UUID.
    Delegates to process_chatbot for validation.

    Args:
        chatbot_id: Optional string chatbot ID to validate

    Returns:
        UUID representation of chatbot ID or None if input is None

    Raises:
        HTTPException 404 if chatbot not found
        HTTPException 400 if invalid UUID format
    """
    return await process_chatbot(chatbot_id)


@overload
async def process_user(user_id: str) -> UUID: ...


@overload
async def process_user(user_id: str | None) -> UUID | None: ...


async def process_user(user_id: str | None) -> UUID | None:
    """
    Dependency to process a user_id parameter as UUID.
    Validates that the user exists in the database.

    Args:
        user_id: String user ID or None

    Returns:
        UUID representation of the user ID or None

    Raises:
        HTTPException 404 if user not found
        HTTPException 400 if invalid UUID format
    """
    user_uuid = convert_id_to_uuid(user_id)

    if user_uuid is not None:
        is_existed = await UserReadOperation.is_exists(user_uuid)
        if not is_existed:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"User with ID {user_id} not found.",
            )

    return convert_id_to_uuid(user_id)


async def process_user_id_opt(user_id: str | None = None) -> UUID | None:
    """
    Dependency to process an optional user_id parameter as UUID.
    Delegates to process_user for validation.

    Args:
        user_id: Optional string user ID to validate

    Returns:
        UUID representation of user ID or None if input is None

    Raises:
        HTTPException 404 if user not found
        HTTPException 400 if invalid UUID format
    """
    return await process_user(user_id)


async def process_user_id(user_id: str) -> UUID:
    """
    Dependency to process a required user_id parameter as UUID.
    Delegates to process_user for validation.

    Args:
        user_id: String user ID to validate

    Returns:
        UUID representation of user ID

    Raises:
        HTTPException 404 if user not found
        HTTPException 400 if invalid UUID format
    """
    return await process_user(user_id)


@overload
async def process_session(session_id: str) -> UUID: ...


@overload
async def process_session(session_id: str | None) -> UUID | None: ...


async def process_session(session_id: str | None) -> UUID | None:
    """
    Dependency to process a session_id parameter as UUID.
    Validates that the session exists in the database.

    Args:
        session_id: String session ID or None

    Returns:
        UUID representation of the session ID or None

    Raises:
        HTTPException 404 if session not found
        HTTPException 400 if invalid UUID format
    """
    session_uuid = convert_id_to_uuid(session_id)

    if session_uuid is not None:
        is_existed = await SessionReadOperation.is_existed(session_uuid)
        if not is_existed:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Session with ID {session_id} not found.",
            )

    return convert_id_to_uuid(session_id)


async def process_session_id(session_id: str) -> UUID:
    """
    Dependency to process a required session_id parameter as UUID.
    Delegates to process_session for validation.

    Args:
        session_id: String session ID to validate

    Returns:
        UUID representation of session ID

    Raises:
        HTTPException 404 if session not found
        HTTPException 400 if invalid UUID format
    """
    return await process_session(session_id)


async def process_session_id_opt(session_id: str | None = None) -> UUID | None:
    """
    Dependency to process an optional session_id parameter as UUID.
    Delegates to process_session for validation.

    Args:
        session_id: Optional string session ID to validate

    Returns:
        UUID representation of session ID or None if input is None

    Raises:
        HTTPException 404 if session not found
        HTTPException 400 if invalid UUID format
    """
    return await process_session(session_id)


@overload
async def process_message(message_id: str) -> UUID: ...


@overload
async def process_message(message_id: str | None) -> UUID | None: ...


async def process_message(message_id: str | None) -> UUID | None:
    """
    Dependency to process a message_id parameter as UUID.
    Validates that the message exists in the database.

    Args:
        message_id: String message ID or None

    Returns:
        UUID representation of the message ID or None

    Raises:
        HTTPException 404 if message not found
        HTTPException 400 if invalid UUID format
    """
    message_uuid = convert_id_to_uuid(message_id)

    if message_uuid is not None:
        is_existed = await GroupMessageReadOperation.is_existed(message_uuid)
        if not is_existed:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Message with ID {message_id} not found.",
            )

    return convert_id_to_uuid(message_id)


async def process_message_id(message_id: str) -> UUID:
    """
    Dependency to process a required message_id parameter as UUID.
    Delegates to process_message for validation.

    Args:
        message_id: String message ID to validate

    Returns:
        UUID representation of message ID

    Raises:
        HTTPException 404 if message not found
        HTTPException 400 if invalid UUID format
    """
    return await process_message(message_id)


async def process_message_id_opt(message_id: str | None = None) -> UUID | None:
    """
    Dependency to process an optional message_id parameter as UUID.
    Delegates to process_message for validation.

    Args:
        message_id: Optional string message ID to validate

    Returns:
        UUID representation of message ID or None if input is None

    Raises:
        HTTPException 404 if message not found
        HTTPException 400 if invalid UUID format
    """
    return await process_message(message_id)


@overload
async def process_wallet(wallet: str) -> str: ...


@overload
async def process_wallet(wallet: str | None) -> str | None: ...


async def process_wallet(wallet: str | None) -> str | None:
    """
    Dependency to validate a wallet address.
    Ensures the wallet address starts with '0x'.

    Args:
        wallet: Wallet address string or None

    Returns:
        Original wallet address or None

    Raises:
        HTTPException 400 if wallet address doesn't start with 0x
    """
    if wallet is None:
        return None

    if not wallet.startswith("0x"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Wallet address must start with 0x",
        )
    return wallet


async def process_wallet_id(wallet: str) -> str:
    """
    Dependency to process a required wallet address.
    Delegates to process_wallet for validation.

    Args:
        wallet: Wallet address string to validate

    Returns:
        Validated original wallet address

    Raises:
        HTTPException 400 if wallet address doesn't start with 0x
    """
    return await process_wallet(wallet)


async def process_wallet_id_opt(wallet: str | None = None) -> str | None:
    """
    Dependency to process an optional wallet address.
    Delegates to process_wallet for validation.

    Args:
        wallet: Optional wallet address string to validate

    Returns:
        Validated original wallet address or None if input is None

    Raises:
        HTTPException 400 if wallet address doesn't start with 0x
    """
    return await process_wallet(wallet)


IdDepOpt = Annotated[UUID | None, Depends(process_id_opt)]
IdDep = Annotated[UUID, Depends(process_id)]
ClientIdDepOpt = Annotated[UUID | None, Depends(process_client_id_opt)]
ClientIdDep = Annotated[UUID, Depends(process_client_id)]
ChatbotIdDepOpt = Annotated[UUID | None, Depends(process_chatbot_id_opt)]
ChatbotIdDep = Annotated[UUID, Depends(process_chatbot_id)]
UserIdDepOpt = Annotated[UUID | None, Depends(process_user_id_opt)]
UserIdDep = Annotated[UUID, Depends(process_user_id)]
SessionIdDepOpt = Annotated[UUID | None, Depends(process_session_id_opt)]
SessionIdDep = Annotated[UUID, Depends(process_session_id)]
WalletDepOpt = Annotated[str | None, Depends(process_wallet_id_opt)]
WalletDep = Annotated[str, Depends(process_wallet_id)]
MessageIdDepOpt = Annotated[UUID | None, Depends(process_message_id_opt)]
MessageIdDep = Annotated[UUID, Depends(process_message_id)]
