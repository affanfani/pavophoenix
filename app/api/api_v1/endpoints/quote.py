from fastapi import APIRouter
from ....utils import models

router = APIRouter()


@router.get("/{uid}")
async def get_quote(uid: str):
    # TODO this is a stub function; I don't even have the return class completed yet
    return uid
