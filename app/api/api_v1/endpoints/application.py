from fastapi import APIRouter
from ....utils import models
from ....providers.stetson import call_stetson

router = APIRouter()


@router.post("/")
async def post_application(application: models.NewApplication):
    response = await call_stetson(application)
    return response
