from fastapi import APIRouter
from ..models import quote as qt
from ..models.systems import testing

router = APIRouter()


@router.get("/{uid}")
async def get_agreement(uid: str) -> qt.Agreements:
    # TODO SOON add query string where you can request the signed, the unsigned, or both
    quote = await qt.Quote.from_uid(uid)
    if quote.agreements_refreshed:
        return quote.agreements
    else:
        agreements = await testing.add_agreement_to_db(uid)
        return agreements
