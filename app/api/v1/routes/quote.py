from typing import Optional
from decimal import Decimal
from datetime import datetime
from fastapi import APIRouter, Depends, Response, status, Body, UploadFile, File, Form
from sqlalchemy.orm import Session
from app.core.middleware.oauth import require_scopes
from app.db.database import session_scope
from app.schemas.quote import AcceptQuoteDTO, UpdateQuoteDTO, ApplicationDTORefreshQuote
from app.services.quote import QuoteService
from app.core.log import logger


router = APIRouter()

@router.get("/{quote_uid}")
@router.get("/{quote_uid}/")
async def get_quote(
    quote_uid: str,
    db: Session = Depends(session_scope),
    _=Depends(require_scopes(["get:quote", "*:api"]))
):
    quote_service = QuoteService(db, quote_uid)
    
    return await quote_service.refresh(quote_uid)

@router.post("/refresh_accepted/{quote_uid}")
async def refresh_quote_accepted(
    quote_uid: str,
    quote_info: ApplicationDTORefreshQuote ,
    db: Session = Depends(session_scope),
    _=Depends(require_scopes(["post:refresh_quote_accepted", "*:api"]))
):
    """Refresh the status of a quote to 'accepted'."""
    quote_service = QuoteService(db)
    quote_id = quote_info.quote_id
    
    return await quote_service.refresh_status_accepted(quote_uid,quote_id)


@router.post("/{quote_uid}/accept")
@router.post("/{quote_uid}/accept/")
async def accept_quote(
    quote_uid: str,
    data: AcceptQuoteDTO = Body(...),
    db: Session = Depends(session_scope),
    _=Depends(require_scopes(["accept:quote", "*:api"]))
):
    quote_service = QuoteService(db, quote_uid)
    
    await quote_service.accept(quote_uid, data.application_status,data.dp_collected)

    return Response(status_code=status.HTTP_204_NO_CONTENT)

@router.post("/{quote_uid}/process")
@router.post("/{quote_uid}/process/")
async def process_quote(
    quote_uid: str,
    db: Session = Depends(session_scope),
    _=Depends(require_scopes(["process:quote", "*:api"]))
):
    quote_service = QuoteService(db, quote_uid)

    await quote_service.process(quote_uid)

    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.put("/admin/{quote_uid}")
async def admin_update_quote(
    quote_uid: str,
    request: UpdateQuoteDTO,
    db: Session = Depends(session_scope),
    _=Depends(require_scopes(["post:refresh_quote_accepted", "*:api"]))
):
    logger.info(f"LINAA Campos recibidos: {request.model_dump(exclude_none=True)}")
    
    logger.info(
        "LINAA ROUTER",
        extra={
            "quote_uid": quote_uid,
            "request": request.model_dump(exclude_none=True, exclude_unset=True)
        }
    )
    
    quote_service = QuoteService(db)
    
    return await quote_service.admin_update_quote(quote_uid, request)

