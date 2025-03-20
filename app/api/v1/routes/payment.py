from fastapi import APIRouter, Depends, Response, status, Query, Request
from sqlalchemy.orm import Session
from app.core.middleware.oauth import require_scopes
from app.db.database import session_scope

from app.schemas.payment import PaymentRequestDTO, AddPaymentRequestDTO
from app.services.payments.payment import PaymentService

router = APIRouter()

@router.post("")
@router.post("/")
async def create_payment(
    payment: PaymentRequestDTO,
    request: Request,
    db: Session = Depends(session_scope),
    _=Depends(require_scopes(["post:payment", "*:api"]))
):
    paymentService = await PaymentService.create(db, payment.application_uid)
    response = await paymentService.make_payment(payment, request)

    return response

@router.get("/payment_history/{application_uid}")
@router.get("/payment_history/{application_uid}/")
async def get_payment_history(
    application_uid: str,
    db: Session = Depends(session_scope),
    _=Depends(require_scopes(["get:paymnet", "*:api"]))
):
    paymentService = await PaymentService.create(db, application_uid)

    response = await paymentService.get_payment_history()

    return response

@router.get("/{application_uid}")
@router.get("/{application_uid}/")
async def get_payment_information(
    application_uid: str,
    db: Session = Depends(session_scope),
    custom_amount: float = Query(0),
    _=Depends(require_scopes(["get:paymnet", "*:api"]))
):
    paymentService = await PaymentService.create(db, application_uid)

    print(f"Custom amount route: {custom_amount}")
    
    response = await paymentService.get_payment_information(custom_amount)

    return response

@router.post("/add_payment")
@router.post("/add_payment/")
async def create_manual_payment(
    payment: AddPaymentRequestDTO,
    db: Session = Depends(session_scope),
    _=Depends(require_scopes(["post:payment", "*:api"]))
):
    
    paymentService = PaymentService(db)
    response = await paymentService.add_new_payment(payment)

    return response
