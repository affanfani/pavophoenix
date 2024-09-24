from fastapi import APIRouter, Depends, Response, status 
from sqlalchemy.orm import Session
from app.core.middleware.oauth import require_scopes
from app.db.database import session_scope

from app.schemas.payment import PaymentRequestDTO
from app.services.payment import PaymentService

router = APIRouter()

@router.post("")
@router.post("/")
async def create_payment(
    payment: PaymentRequestDTO,
    db: Session = Depends(session_scope),
    _=Depends(require_scopes(["post:payment", "*:api"]))
):
    paymentService = PaymentService(db, payment.application_uid)

    response = await paymentService.make_payment(payment)

    return response

@router.get("/{application_uid}")
@router.get("/{application_uid}/")
async def get_payment_information(
    application_uid: str,
    db: Session = Depends(session_scope),
    _=Depends(require_scopes(["get:paymnet", "*:api"]))
):
    paymentService = PaymentService(db, application_uid)

    response = await paymentService.get_payment_information()

    return response

@router.get("/{application_uid}/transaction_fees/{amount}")
@router.get("/{application_uid}/transaction_fees/{amount}/")
async def get_transaction_fees(
    application_uid: str,
    amount: float,
    db: Session = Depends(session_scope),
    _=Depends(require_scopes(["get:transaction_fees", "*:api"]))
):
    paymentService = PaymentService(db, application_uid)

    response = await paymentService.get_transaction_fees(amount)

    return response