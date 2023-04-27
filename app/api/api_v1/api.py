from fastapi import APIRouter

# from .endpoints.internal import agency, carrier, general_agency, intermediary, hello

from .endpoints import (
    application,
    quote,
    policy,
    agreement,
)

router = APIRouter()
# router.include_router(hello.router, prefix="/hello", tags=["Greeting"])
router.include_router(application.router, prefix="/application", tags=["Applications"])
router.include_router(quote.router, prefix="/quote", tags=["Quotes"])
router.include_router(policy.router, prefix="/policy", tags=["Policies"])
router.include_router(agreement.router, prefix="/agreement", tags=["Agreements"])
# router.include_router(insured.router, prefix="/insured", tags=["Insureds"])
# router.include_router(general_agency.router, prefix="/generalAgency", tags=["Entities"])
# router.include_router(agency.router, prefix="/agency", tags=["Entities"])
# router.include_router(carrier.router, prefix="/carrier", tags=["Entities"])
# router.include_router(intermediary.router, prefix="/intermediary", tags=["Entities"])
