from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status

from api import (
    ClientReadOperation,
    ClientWriteOperation,
    logger,
    models,
)
from api.config import Configs
from api.dependencies import (
    IdDep,
    IdDepOpt,
    WalletDepOpt,
    verify_private_jwt_access_token,
)
from api.routers.utils import extract_client
from database.mongo.schema import Client, ClientView
from hooks.error import ResourceDuplication, ResourceNotFound

router = APIRouter(
    prefix="/clients",
    tags=[Configs.get_client_tag()],
    dependencies=[Depends(verify_private_jwt_access_token)],
)


class Processor:
    """
    Processor class for handling client-related operations.
    Provides static methods for creating, updating, retrieving, and checking client existence.
    """

    @staticmethod
    async def create_client(client_input: models.ClientCreationInput) -> Client:
        """
        Create a new client in the system.

        Args:
            client_input: An object containing:
                - name: str (Client name)
                - wallet: str (Wallet address)
                - metadata: dict (Optional metadata)

        Returns:
            The created client object.
        """
        try:
            created_client = await ClientWriteOperation.create_client(
                client_input.model_dump()
            )
            return created_client
        except ValueError as e:
            logger.warning(e)
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
        except ResourceDuplication:
            message: str = "The client name or wallet is already in use"
            logger.warning(message)
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=message)
        except Exception as e:
            logger.exception(f"Unexpected error when create client: {e}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e)
            )

    @staticmethod
    async def update_client(
        id: UUID,
        client_input: models.ClientUpdateInput,
    ) -> models.PATCHResponse:
        """
        Update an existing client.

        Args:
            id: UUID (Client ID)
            client_input: Object with updatable fields.

        Returns:
            None
        """
        try:
            await ClientWriteOperation.update_client(
                id=id, name=client_input.name, metadata=client_input.metadata
            )
            return models.PATCHResponse(
                message="Client updated successfully",
                data=client_input.model_dump(exclude_unset=True),
            )
        except ValueError as e:
            logger.warning(e)
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
        except ResourceDuplication:
            message: str = "The client name or wallet is already in use"
            logger.warning(message)
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=message)
        except Exception as e:
            logger.exception(f"Unexpected error when update client: {e}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e)
            )

    @staticmethod
    async def get_client(id: UUID | None, wallet: str | None) -> ClientView:
        """
        Retrieve a client by ID or wallet address.

        Args:
            id: UUID | None (Client ID)
            wallet: str | None (Wallet address)

        Returns:
            The client view object.
        """
        if id is None and wallet is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="At least one of id or wallet must be provided",
            )
        try:
            found_client = await ClientReadOperation.read_client_data(
                id=id if id else None,
                wallet=wallet if wallet else None,
            )
            return found_client
        except ResourceNotFound as e:
            logger.warning(str(e))
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
        except ValueError as e:
            logger.warning(e)
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
        except Exception as e:
            logger.exception(f"Unexpected error when get client: {e}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e)
            )

    @staticmethod
    async def is_name_existed(name: str) -> bool:
        """
        Check if a client name already exists.

        Args:
            name: str (Client name)

        Returns:
            bool: True if exists, False otherwise.
        """
        try:
            _ = await ClientReadOperation.read_client_data(name=name)
            return True
        except ResourceNotFound:
            return False
        except ValueError as e:
            logger.warning(e)
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
        except Exception as e:
            logger.exception(f"Unexpected error when get client: {e}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e)
            )


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=models.ClientCreationOutput,
)
async def create_client(
    client_input: models.ClientCreationInput,
    current_client_jwt: Annotated[
        dict[str, Any], Depends(verify_private_jwt_access_token)
    ],
):
    """
    Create a new client.

    **Request Body:**
    - name: string (required) - Name of the client
    - wallet: string (required) - Wallet address (must match JWT)
    - metadata: object (optional) - Additional metadata

    **Returns:**
    - id: string (UUID)
    - name: string
    - wallet: string
    - metadata: object
    - created_at: string (datetime)
    - updated_at: string (datetime)
    """
    # Verify the client ownership
    if extract_client(current_client_jwt) != client_input.wallet:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="The client is not authorized to create a new client",
        )
    # Process the client creation
    return await Processor.create_client(client_input)


@router.patch(
    "/{id}",
    status_code=status.HTTP_200_OK,
    response_model=models.PATCHResponse,
)
async def update_client(
    id: IdDep,
    client_input: models.ClientUpdateInput,
    current_client_jwt: Annotated[
        dict[str, Any], Depends(verify_private_jwt_access_token)
    ],
):
    """
    Update an existing client.

    **Path Parameter:**
    - id: string (UUID) - Client ID

    **Request Body:**
    - name: string (optional) - New client name
    - metadata: object (optional) - New metadata

    **Returns:**
    - message: string
    - data: object (fields that were updated)
    """
    # Verify the client ownership
    client_db_data = await ClientReadOperation.read_client_data(id=id)
    if extract_client(current_client_jwt) != client_db_data.wallet:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="The client is not authorized to create a new client",
        )
    # Process the client update
    return await Processor.update_client(id, client_input)


@router.get("", status_code=status.HTTP_200_OK, response_model=models.ClientReadOutput)
async def get_client(
    id: IdDepOpt,
    wallet: WalletDepOpt,
    current_client_jwt: Annotated[
        dict[str, Any], Depends(verify_private_jwt_access_token)
    ],
):
    """
    Get a client by ID or wallet.

    **Query Parameters:**
    - id: string (UUID, optional)
    - wallet: string (optional)

    **Returns:**
    - uuid: string (UUID)
    - name: string
    - wallet: string
    - metadata: object
    - created_at: string (datetime)
    - updated_at: string (datetime)
    """
    wallet_from_jwt = extract_client(current_client_jwt)
    found_client = await Processor.get_client(id=id, wallet=wallet)

    if found_client.wallet != wallet_from_jwt:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="The client is not authorized to get this client",
        )
    return found_client


@router.get("/utils/is-existed", status_code=status.HTTP_200_OK, response_model=bool)
async def is_existed(name: str):
    """
    Check if a client name exists.

    **Query Parameters:**
    - name: string (required)

    **Returns:**
    - true/false
    """
    return await Processor.is_name_existed(name=name)
