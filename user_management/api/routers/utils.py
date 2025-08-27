from typing import Any

from api import models


def extract_client(jwt_data: dict[str, Any]) -> str:
    client_jwt_data = models.JWTPayload(**jwt_data)
    return client_jwt_data.sub
