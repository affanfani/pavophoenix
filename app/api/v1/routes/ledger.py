from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.core.middleware.oauth import require_scopes
from app.db.database import session_scope
from app.services.ledger import LedgerService

router = APIRouter()

@router.get("/")
async def get_ledger(
    agency_id: str,
    application_uid: str,
    db: Session = Depends(session_scope),
    _=Depends(require_scopes(["get:ledger", "*:api"]))
):
    ledger_service = LedgerService(db)
    
    return await ledger_service.get_ledger_for_agency(agency_id, application_uid)
