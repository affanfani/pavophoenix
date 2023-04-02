from fastapi import APIRouter
from ....util import model
from ....providers.stetson import call_stetson

router = APIRouter()


@router.post("/")
async def post_application(application: model.NewApplication):
    response = await call_stetson(application)
    return response
