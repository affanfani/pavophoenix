from fastapi import APIRouter
from ....util import model, dais

router = APIRouter()


@router.post("/")
async def translate_dais_to_pavo(application: dais.DaisApplication):
    return model.ResponseApplication.create_response(application.application())
