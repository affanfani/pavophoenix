from fastapi import APIRouter

router = APIRouter()


@router.get("/{uid}")
async def get_quote(uid: str):
    # TODO this is a stub function; I don't even have the return class completed yet
    return uid


@router.patch("/{uid}")
async def patch_quote(uid: str):
    # This is to tell us that the quote has been paid and it kicks of the signature flow.
    # TODO this is a stub function; I don't even have the return class completed yet
    return uid
