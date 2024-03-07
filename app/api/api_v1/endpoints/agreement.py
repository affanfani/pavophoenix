from fastapi import APIRouter  # , Depends, HTTPException

from ..models import quote as qt
from ..models.systems import testing

router = APIRouter()

@router.post("/", include_in_schema=False)
async def get_agreement_by_post(
    uid_dict: dict[str, str],
    # NOTE this is only a POST request because it includes the UID in the request body.
    # it only does that as a workaround for Dais not (at time of launch) supporting path parameters.
    # so though it is a POST request, we use the `get:agreement` scope.
) -> qt.Agreements:
    """
    Workaround for Dais not yet supporting path parameters.
    Since Dais does not support JWTs, we're ripping out JWT checking for this endpoint for now.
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
) -> qt.Agreements:
    
    quote = await qt.Quote.from_uid(uid)
    if quote.agreements_refreshed:
        return quote.agreements
    else:
        agreements = await testing.add_agreement_to_db(uid)
        return agreements
