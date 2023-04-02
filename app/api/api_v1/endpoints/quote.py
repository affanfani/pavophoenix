from fastapi import APIRouter
from ....utils.dais import DaisApplication
from ....providers.stetson import call_stetson


router = APIRouter()


@router.post("/")
async def get_quotes(daisApplication: DaisApplication):
    application = daisApplication.application()
    response = await call_stetson(application)
    return response
