from fastapi import APIRouter

router = APIRouter()


@router.get("/{uid}")
async def get_quote(uid: str):
    # TODO this is a stub function; I don't even have the return class completed yet
    return uid
