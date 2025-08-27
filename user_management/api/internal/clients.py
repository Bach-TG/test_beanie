from fastapi import APIRouter, Depends, status

from api import (
    models,
)
from api.config import Configs
from api.dependencies import IdDep, IdDepOpt, WalletDepOpt, verify_api_key
from api.routers.clients import Processor

router = APIRouter(
    prefix="/internal/clients",
    tags=[Configs.get_client_tag()],
    dependencies=[Depends(verify_api_key)],
)


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=models.ClientCreationOutput,
)
async def create_client(
    client_input: models.ClientCreationInput,
):
    return await Processor.create_client(client_input)


@router.patch(
    "/{id}",
    status_code=status.HTTP_200_OK,
    response_model=models.PATCHResponse,
)
async def update_client(
    id: IdDep,
    client_input: models.ClientUpdateInput,
):
    return await Processor.update_client(id=id, client_input=client_input)


@router.get("", status_code=status.HTTP_200_OK, response_model=models.ClientReadOutput)
async def get_client(
    id: IdDepOpt,
    wallet: WalletDepOpt,
):
    return await Processor.get_client(id=id, wallet=wallet)
