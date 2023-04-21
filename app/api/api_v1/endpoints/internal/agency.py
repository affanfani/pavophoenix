from fastapi import APIRouter, HTTPException
from app.api.api_v1.db.NewAgency import save_new_agency

from phoenix.app.api.api_v1.models.internal.NewAgency import NewAgency
from app.utils.models import ResponseAgency

router = APIRouter()


# DONE - low priority internal only.
@router.post("/")
async def post_agency(agency: NewAgency) -> ResponseAgency:
    save_new_agency(agency)

    if not agency.uid:
        raise HTTPException(status_code=500, detail="No UID was set for the agency")
    # Response to have uid and show up in docs.
    response = ResponseAgency.create_response(agency)
    return response


@router.get("/{uid}")
async def get_agency(uid: str) -> ResponseAgency:
    # TODO stub to get the agency
    # DB code has not been written

    # Return same thing as above with uid
    return uid
