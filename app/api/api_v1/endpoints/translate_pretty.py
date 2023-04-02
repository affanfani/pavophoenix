from fastapi import APIRouter
from ....utils import models, dais

router = APIRouter()


@router.post("/")
async def translate_dais_to_pavo(application: dais.DaisApplication):
    return models.ResponseApplication.create_response(application.application())
