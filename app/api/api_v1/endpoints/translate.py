from fastapi import APIRouter
from ....utils.dais import DaisApplication

router = APIRouter()


@router.post("/")
async def translate_dais_to_pavo(application: DaisApplication):
    return application.application()
