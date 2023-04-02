from fastapi import APIRouter
from ....providers.stetson import stetson_dais_test

router = APIRouter()


@router.get("/")
async def get_stetson_dais_test():
    return stetson_dais_test
