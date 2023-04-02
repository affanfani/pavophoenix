from fastapi import APIRouter
from ....utils.dais import DaisApplication
from ....providers.stetson import call_stetson, stetson_dais_test

router = APIRouter()


@router.get("/")
async def ping_finance_pro():
    # for now we use a hard-coded sample request from Stetson
    application = DaisApplication(**stetson_dais_test).application()
    response = await call_stetson(stetson_application=application)
    return response
