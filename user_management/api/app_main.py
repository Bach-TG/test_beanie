import binascii
import random
import secrets
import string
from typing import Any

import uvicorn
from cachetools import LRUCache
from eth_account import Account
from eth_account.messages import encode_defunct
from fastapi import HTTPException, status
from prometheus_client import REGISTRY
from prometheus_client.openmetrics.exposition import (
    CONTENT_TYPE_LATEST,
    generate_latest,
)
from starlette.responses import Response
from uvicorn.config import LOGGING_CONFIG

from api import (
    app,
    models,
)
from api.config import Configs
from api.dependencies import (
    create_jwt_access_token,
)
from api.internal import chatbots as internal_chatbots
from api.internal import clients as internal_clients
from api.routers import (
    chatbots,
    clients,
    conversations,
    group_messages,
    sessions,
    users,
)
from config.settings import app_config

MAX_NONCE_STORE = 50
nonce_store: LRUCache[str, str] = LRUCache(MAX_NONCE_STORE)


app.include_router(clients.router)
app.include_router(internal_clients.router)
app.include_router(chatbots.router)
app.include_router(internal_chatbots.router)
app.include_router(users.router)
app.include_router(sessions.router)
app.include_router(conversations.router)
app.include_router(group_messages.router)


@app.get("/health", include_in_schema=False, tags=[Configs.get_utility_tag()])
def health_check() -> dict[str, str]:
    """
    Health check endpoint to verify the service is running.
    **Returns:**
    - status: "ok"
    """
    return {"status": "ok"}


@app.get("/metrics", include_in_schema=False, tags=[Configs.get_utility_tag()])
def metrics() -> Response:
    return Response(
        generate_latest(REGISTRY), headers={"Content-Type": CONTENT_TYPE_LATEST}
    )


@app.post(
    "/auth/nonce",
    status_code=status.HTTP_201_CREATED,
    response_model=str,
    tags=[Configs.get_utility_tag()],
)
async def generate_nonce_request(data: models.WalletSignatureRequest):
    """
    Generate a nonce for wallet signature verification.

    **Request Body:**
    - address: str (wallet address, required)
    - message: str (message template containing a nonce placeholder, required)
    - nonce_placeholder: str (the placeholder in the message to be replaced by the generated nonce, required)

    **Returns:**
    - str: Message to be signed by the wallet, with the nonce inserted.
    """
    nonce: str = "".join(random.choices(string.ascii_letters + string.digits, k=16))
    raw_message: str = data.message
    nonce_placeholder: str = data.nonce_placeholder

    if raw_message.count(nonce_placeholder) != 1:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"The nonce placeholder '{nonce_placeholder}' is not found or > 1 in the message",
        )

    user_validation_message: str = raw_message.replace(nonce_placeholder, nonce)

    nonce_store[data.address] = user_validation_message

    return user_validation_message


@app.post(
    "/auth/private-token",
    status_code=status.HTTP_200_OK,
    response_model=models.AuthToken,
    tags=[Configs.get_utility_tag()],
)
async def verify_signature(data: models.WalletSignatureVerify):
    """
    Verify a wallet signature and issue a private JWT token.

    **Request Body:**
    - address: string (wallet address, required)
    - signature: string (required)

    **Returns:**
    - access_token: string (JWT)
    - token_type: string
    """
    address = data.address
    nonce = nonce_store.get(address)

    if not nonce:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The nonce is not found",
        )

    # Recover the signer address from the signature
    message = encode_defunct(text=nonce)
    try:
        recovered_address: str = Account.recover_message(
            message, signature=data.signature
        )
    except binascii.Error as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"The signature is not valid : {e}",
        )

    if recovered_address != address:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="The signature is not valid",
        )

    jwt_payload: models.JWTPayload = models.JWTPayload(
        sub=address, scope=models.JWTScope.PRIVATE
    )
    acess_token: str = create_jwt_access_token("private", jwt_payload.model_dump())

    # Remove the nonce after the verification
    del nonce_store[address]

    return models.AuthToken(access_token=acess_token)


@app.post(
    "/auth/public-token",
    status_code=status.HTTP_201_CREATED,
    response_model=models.AuthToken,
    tags=[Configs.get_utility_tag()],
)
def get_public_token():
    """
    Issue a public JWT token for guest access.

    **Returns:**
    - access_token: string (JWT)
    - token_type: string
    """
    guest_id: str = secrets.token_hex(16)
    jwt_payload = models.JWTPayload(sub=guest_id, scope=models.JWTScope.PUBLIC)

    access_token: str = create_jwt_access_token("public", jwt_payload.model_dump())
    return models.AuthToken(access_token=access_token)


if __name__ == "__main__":
    log_config: dict[str, Any] = LOGGING_CONFIG.copy()
    # Customize Uvicorn log format to include OpenTelemetry trace and span IDs
    log_config["formatters"]["access"]["fmt"] = app_config.UVICORN_LOGGING_FORMAT
    uvicorn.run(
        "__main__:app",
        host="0.0.0.0",
        port=8000,
        log_config=log_config,
    )
