from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.core.middleware.oauth import require_scopes
from app.db.database import session_scope

from app.services.line_of_business import LineOfBusinessService

router = APIRouter()


@router.get("")
async def list_lobs(
    db: Session = Depends(session_scope),
    _=Depends(require_scopes(["list:line_of_business", "*:api"]))
):
    lob_service = LineOfBusinessService(db)

    return await lob_service.list()
