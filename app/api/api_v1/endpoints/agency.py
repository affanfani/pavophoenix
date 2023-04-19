from fastapi import APIRouter, HTTPException
from app.api.api_v1.db.NewAgency import save_new_agency

from app.api.api_v1.models.NewAgency import NewAgency
from app.utils.models import ResponseAgency

router = APIRouter()


@router.post("/")
async def post_agency(agency: NewAgency) -> ResponseAgency:
    save_new_agency(agency)

    if not agency.uid:
        raise HTTPException(status_code=500, detail="No uid was set for the agency")

    response = ResponseAgency.create_response(agency)
    return response


@router.get("/{uid}")
async def get_agency(uid: str) -> ResponseAgency:
    # TODO stub to get the agency
    # DB code has not been written
    return uid
