from fastapi import APIRouter

from app.api.api_v1.endpoints import send_quotes

# from .endpoints.internal import agency, carrier, general_agency, intermediary, hello

from .endpoints import (
    hello,
    application,
    policy,
    quote,
    agreement,
    accept,
    abandon,
    agency,
)

# TODO design oversight: I keep writing the Patch Request classes to require a UID
# so for now I've used the pattern of including an `add_uid()` method to remember to add the UID

router = APIRouter()
router.include_router(hello.router, prefix="/hello", tags=["Greeting"])
router.include_router(application.router, prefix="/application", tags=["Applications"])
router.include_router(quote.router, prefix="/quote", tags=["Quotes"])
router.include_router(policy.router, prefix="/policy", tags=["Policies"])
router.include_router(agreement.router, prefix="/agreement", tags=["Agreements"])
router.include_router(accept.router, prefix="/accept", tags=["Offer Acceptance"])
router.include_router(abandon.router, prefix="/abandon", tags=["Abandon Offer"])
router.include_router(send_quotes.router, prefix="/send_quotes", tags=["Send Quotes"])
# router.include_router(insured.router, prefix="/insured", tags=["Insureds"])
# router.include_router(general_agency.router, prefix="/generalAgency", tags=["Entities"])
router.include_router(agency.router, prefix="/agency", tags=["Entities"])
# router.include_router(carrier.router, prefix="/carrier", tags=["Entities"])
# router.include_router(intermediary.router, prefix="/intermediary", tags=["Entities"])
