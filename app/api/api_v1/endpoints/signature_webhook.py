import os

from fastapi import APIRouter, status
from fastapi.responses import Response
from ..models import quote as qt
from aws_lambda_powertools import Logger

# Set up logger
logger = Logger(level=os.environ.get("LOG_LEVEL", "INFO"))

router = APIRouter()


@router.post("/{uid}")
async def signature_webhook(uid: str):
    """
    A placeholder webhook that will be used when the signnow api is called to sign the agreement.
    """
    return Response(status_code=status.HTTP_200_OK)
