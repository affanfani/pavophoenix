from fastapi import APIRouter, Depends, HTTPException

from ..models import quote as qt
from ..models.systems import testing
from ..middleware.jwt import assert_access_conditions

router = APIRouter()


@router.post("/")
async def get_agreement_by_post(
    uid_dict: dict[str, str],
    # NOTE this is only a POST request because it includes the UID in the request body.
    # it only does that as a workaround for Dais not (at time of launch) supporting path parameters.
    # so though it is a POST request, we use the `get:agreement` scope.
    jwt=Depends(
        assert_access_conditions(
            required_scopes=["get:agreement"],
            required_claims=["applicationUID"],
        )
    ),
) -> qt.Agreements:
    """
    Workaround for Dais not yet supporting path parameters.
    """
    assert isinstance(uid_dict, dict), "request is a dictionary"
    assert "uid" in uid_dict, "request dict includes UID"

    uid = uid_dict["uid"]
    authorized_uids = await qt.get_quote_uids_from_application_uid(jwt.applicationUID)
    if uid not in authorized_uids:
        raise HTTPException(
            status_code=401,
            detail=f"applicationUID {jwt.applicationUID} in JWT "
            f"does not correspond to quoteUID {uid} in JSON request",
        )

    quote = await qt.Quote.from_uid(uid)
    if quote.agreements_refreshed:
        return quote.agreements
    else:
        agreements = await testing.add_agreement_to_db(uid)
        return agreements


@router.get("/{uid}")
async def get_agreement(
    uid: str,
    jwt=Depends(
        assert_access_conditions(
            required_scopes=["get:agreement"],
            required_claims=["applicationUID"],
        )
    ),
) -> qt.Agreements:
    # TODO SOON add query string where you can request the signed, the unsigned, or both
    authorized_uids = await qt.get_quote_uids_from_application_uid(jwt.applicationUID)
    if uid not in authorized_uids:
        raise HTTPException(
            status_code=401,
            detail=f"applicationUID {jwt.applicationUID} in JWT "
            f"does not correspond to quoteUID {uid} from path parameter",
        )

    quote = await qt.Quote.from_uid(uid)
    if quote.agreements_refreshed:
        return quote.agreements
    else:
        agreements = await testing.add_agreement_to_db(uid)
        return agreements
