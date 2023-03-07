from fastapi import APIRouter
from ....partners.stetson import stetson_dais_test

router = APIRouter()


@router.get("/")
async def get_stetson_dais_test():
    return stetson_dais_test
