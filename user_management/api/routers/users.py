from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status

from api import (
    ChatbotWriteOperation,
    UserReadOperation,
    UserWriteOperation,
    logger,
    models,
)
from api.config import Configs
from api.dependencies import (
    ChatbotIdDep,
    ChatbotIdDepOpt,
    IdDep,
    IdDepOpt,
    WalletDepOpt,
    verify_access,
)
from database.mongo.schema import User
from hooks.error import ResourceDuplication, ResourceNotFound

router = APIRouter(
    prefix="/users",
    tags=[Configs.get_user_tag()],
    dependencies=[Depends(verify_access)],
)


class Processor:
    """
    Processor class for user-related operations.
    Provides static methods for creating, updating, retrieving, and deleting users.
    """

    @staticmethod
    async def create_user(
        from_chatbot: UUID, user_input: models.UserCreationInput
    ) -> User:
        """
        Create a new user.

        Args:
            from_chatbot: UUID - The chatbot ID this user belongs to
            user_input: An object containing:
                - wallet: str | None
                - telegram_id: str | None
                - other_id: str | None
                - metadata: dict

        Returns:
            The created user object.
        """
        try:
            user_to_create: dict[str, Any] = user_input.model_dump()
            user_to_create["from_chatbot"] = from_chatbot

            created_user = await UserWriteOperation.create_user(user_to_create)
            await ChatbotWriteOperation.update_chatbot(
                id=from_chatbot, add_user=True
            )  # Increment the user count for this chatbot
            return created_user
        except ValueError as e:
            logger.warning(e)
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
        except ResourceNotFound as e:
            logger.warning(str(e))
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
        except ResourceDuplication:
            message: str = "The user wallet, telegram ID, or other ID is already in use"
            logger.warning(message)
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=message)
        except Exception as e:
            logger.exception(f"Unexpected error when create user: {e}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e)
            )

    @staticmethod
    async def update_user(
        id: UUID, user_input: models.UserUpdateInput
    ) -> models.PATCHResponse:
        """
        Update an existing user.

        Args:
            id: UUID (User ID)
            user_input: Object with updatable fields.

        Returns:
            PATCHResponse with message and updated fields.
        """
        try:
            await UserWriteOperation.update_user(
                id=id,
                user_wallet=user_input.wallet,
                telegram_id=user_input.telegram_id,
                other_id=user_input.other_id,
                metadata=user_input.metadata,
            )
            return models.PATCHResponse(
                message="User is updated",
                data=user_input.model_dump(exclude_unset=True),
            )
        except ValueError as e:
            logger.warning(e)
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
        except ResourceDuplication:
            message = "The new data is already in use"
            logger.warning(message)
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=message)
        except ResourceNotFound:
            message = "The user is not found!"
            logger.warning(message)
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=message)
        except Exception as e:
            logger.exception(f"Unexpected error when update user : {e}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e)
            )

    @staticmethod
    async def delete_user(id: UUID) -> None:
        """
        Delete a user by ID.

        Args:
            id: UUID (User ID)

        Returns:
            None
        """
        try:
            await UserWriteOperation.delete_user(id)
        except ValueError as e:
            logger.warning(e)
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
        except ResourceNotFound as e:
            logger.warning(str(e))
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
        except Exception as e:
            logger.exception(f"Unexpected error when delete user: {e}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e)
            )

    @staticmethod
    async def get_user(
        id: UUID | None,
        wallet: str | None,
        chatbot_id: UUID | None,
        telegram_id: str | None,
        other_id: str | None,
    ) -> models.UserReadOutput:
        """
        Retrieve users by various identifiers.

        Args:
            id: UUID | None
            wallet: str | None
            chatbot_id: UUID | None
            telegram_id: str | None
            other_id: str | None

        Returns:
            UserReadOutput containing a list of users.
        """
        if (
            id is None
            and wallet is None
            and chatbot_id is None
            and telegram_id is None
            and other_id is None
        ):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="At least one of id, wallet, chatbot_id, telegram_id or other_id must be provided",
            )
        try:
            found_users = await UserReadOperation.get_user_data(
                id=id if id else None,
                wallet=wallet if wallet else None,
                telegram_id=telegram_id if telegram_id else None,
                other_id=other_id if other_id else None,
                chatbot_id=chatbot_id if chatbot_id else None,
            )
            return models.UserReadOutput(users=found_users)
        except ValueError as e:
            logger.warning(e)
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
        except ResourceNotFound:
            message: str = "The user is not found!"
            logger.warning(message)
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=message)
        except Exception as e:
            logger.exception(f"Unexpected error when reading user: {e}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e)
            )


@router.post(
    "", status_code=status.HTTP_201_CREATED, response_model=models.UserCreationOutput
)
async def create_user(from_chatbot: ChatbotIdDep, user_input: models.UserCreationInput):
    """
    Create a new user.

    **Query Parameter:**
    - from_chatbot: string (UUID, required) - The chatbot ID this user belongs to

    **Request Body:**
    - wallet: string (optional)
    - telegram_id: string (optional)
    - other_id: string (optional)
    - metadata: object (optional)

    **Returns:**
    - id: string (UUID)
    - ...other user fields...
    """
    return await Processor.create_user(from_chatbot, user_input)


@router.patch(
    "/{id}", status_code=status.HTTP_200_OK, response_model=models.PATCHResponse
)
async def update_user(id: IdDep, user_input: models.UserUpdateInput):
    """
    Update an existing user.

    **Path Parameter:**
    - id: string (UUID) - User ID

    **Request Body:**
    - wallet: string (optional)
    - telegram_id: string (optional)
    - other_id: string (optional)
    - metadata: object (optional)

    **Returns:**
    - message: string
    - data: object (fields that were updated)
    """
    return await Processor.update_user(id, user_input)


@router.delete("/{id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_user(id: IdDep):
    """
    Delete a user by ID.

    **Path Parameter:**
    - id: string (UUID) - User ID

    **Returns:**
    - None (204 No Content)
    """
    return await Processor.delete_user(id)


@router.get("", status_code=status.HTTP_200_OK, response_model=models.UserReadOutput)
async def get_user(
    id: IdDepOpt,
    wallet: WalletDepOpt,
    chatbot_id: ChatbotIdDepOpt,
    telegram_id: str | None = None,
    other_id: str | None = None,
):
    """
    Get users by various filters.

    **Query Parameters:**
    - id: string (UUID, optional)
    - wallet: string (optional)
    - chatbot_id: string (UUID, optional)
    - telegram_id: string (optional)
    - other_id: string (optional)

    **Returns:**
    - number_of_users: integer
    - users: list of user objects
    """
    return await Processor.get_user(id, wallet, chatbot_id, telegram_id, other_id)
