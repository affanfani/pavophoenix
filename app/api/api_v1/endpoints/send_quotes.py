# Endpoint that sends all quotes by application uid to the insured.
from typing import Any
from fastapi import APIRouter, Depends

from app.api.api_v1.middleware.jwt import assert_access_conditions

router = APIRouter()


@router.post("/")
async def send_quotes_for_application(
    uid_dict: dict[str, str],
    jwt=Depends(assert_access_conditions(required_scopes=["post:quote"])),
) -> Any:
    return {message: "PLACEHOLDER"}
