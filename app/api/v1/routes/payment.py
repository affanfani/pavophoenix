from fastapi import APIRouter, Depends, Response, status, Query, Request, HTTPException
from sqlalchemy.orm import Session
from app.core.middleware.oauth import require_scopes
from app.db.database import session_scope

from app.schemas.payment import PaymentRequestDTO
from app.services.payments.payment import PaymentService

from app.core.log import logger

router = APIRouter()

@router.post("")
@router.post("/")
async def create_payment(
    payment: PaymentRequestDTO,
    request: Request,
    db: Session = Depends(session_scope),
    _=Depends(require_scopes(["post:payment", "*:api"]))
):
    """
    Create a new payment or setup autopay, for an application.
    
    Args:
        payment (PaymentRequestDTO): The payment request data transfer object containing the payment details.
        request (Request): The FastAPI request object, used to access request-specific data.
        db (Session): The database session dependency.

    Returns:
        dict: A dictionary containing the success status and message of the payment processing.

    Raises:
        GeneralException: If the paid amount is less than or equal to zero, or if the transaction ID is not provided for FirstLink Onetime CC payment.
    """
    
    payment_service = await PaymentService.create(db, payment.application_uid)
    response = await payment_service.make_payment(payment, request)

    return response

@router.get("/payment_history/{application_uid}")
@router.get("/payment_history/{application_uid}/")
async def get_payment_history(
    application_uid: str,
    db: Session = Depends(session_scope),
    _=Depends(require_scopes(["get:paymnet", "*:api"]))
):
    """
    Retrieves the payment history for a specific application.
    
    Args:
        application_uid (str): The unique identifier of the application for which payment details are requested.
        db (Session): The database session dependency.

    Returns:
        dict: A dictionary containing the payment history for the specified application.

    Raises:
        None
    """
    
    payment_service = await PaymentService.create(db, application_uid)

    response = await payment_service.get_payment_history()

    return response

@router.get("/{application_uid}")
@router.get("/{application_uid}/")
async def get_payment_information(
    application_uid: str,
    db: Session = Depends(session_scope),
    custom_amount: float = Query(0),
    _=Depends(require_scopes(["get:paymnet", "*:api"]))
):
    """
    Retrieves a full set of payment information and other into, needed for the insured's payment page.
    
    Args:
        application_uid (str): The unique identifier of the application for which payment details are requested.
        db (Session): The database session dependency.
        custom_amount (float): An optional custom amount. Defaults to 0.  When set to a value greater than 0, it will be used to override the default amount for the payment.

    Returns:
        dict: A dictionary containing the payment information for the specified application.

    Raises:
        None
    """
    
    payment_service = await PaymentService.create(db, application_uid)

    logger.debug("Retrieving payment information", extra={"application_uid": application_uid, "custom_amount": custom_amount})
    
    response = await payment_service.get_payment_information(custom_amount)

    return response

@router.get("/{application_uid}/payment_information")
@router.get("/{application_uid}/payment_information/")
async def application_payment_information(
    application_uid: str,
    db: Session = Depends(session_scope),
    _=Depends(require_scopes(["get:paymnet", "*:api"]))
):
    """
    Retrieve payment details for a specific application.
    This endpoint provides detailed payment information for the application identified by its unique ID.

    Args:
        application_uid (str): The unique identifier of the application for which payment details are requested.
        db (Session): The database session dependency.

    Returns:
        dict: A dictionary containing the payment details for the specified application.

    Raises:
        None
    """
    
    payment_service = await PaymentService.create(db, application_uid)

    response = await payment_service.application_payment_information()

    return response