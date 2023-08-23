from fastapi import APIRouter, Depends

from app.api.api_v1.middleware.jwt import assert_access_conditions
from ..models import quote as qt
from ..models.systems import testing

router = APIRouter()


@router.post("/")
async def get_agreement_by_post(
    uid_dict: dict[str, str],
    jwt=Depends(assert_access_conditions(required_scopes=["post:agreement"])),
) -> qt.Agreements:
    """
    Workaround for Dais not yet supporting path parameters.
    """
    assert isinstance(uid_dict, dict), "request is a dictionary"
    assert "uid" in uid_dict, "request dict includes UID"
    uid = uid_dict["uid"]
    quote = await qt.Quote.from_uid(uid)
    if quote.agreements_refreshed:
        return quote.agreements
    else:
        agreements = await testing.add_agreement_to_db(uid)
        return agreements


@router.get("/{uid}")
async def get_agreement(
    uid: str,
    jwt=Depends(assert_access_conditions(required_scopes=["get:agreement"])),
) -> qt.Agreements:
    # TODO SOON add query string where you can request the signed, the unsigned, or both
    quote = await qt.Quote.from_uid(uid)
    if quote.agreements_refreshed:
        return quote.agreements
    else:
        agreements = await testing.add_agreement_to_db(uid)
        return agreements
