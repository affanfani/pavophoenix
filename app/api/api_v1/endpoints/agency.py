from fastapi import APIRouter, Depends

from app.api.api_v1.middleware.jwt import assert_access_conditions
from ..models import agency as agcy

router = APIRouter()


@router.post("/")
async def post_agency(
    agency: agcy.NewAgencyDTO,
    jwt=Depends(assert_access_conditions(required_scopes=["post:agency"])),
) -> agcy.AgencyResponseDTO:
    new_agency = agcy.Agency.from_dto(agency)
    # TODO add agency to Agile, and add Agile identifier to database
    await new_agency.save_to_db()
    response = new_agency.to_dto()
    return response


# @router.get("/{uid}")
# async def get_agency(
#     uid: str,
#     jwt=assert_access_conditions(required_scopes=["get:agency"]),
# ) -> agcy.AgencyResponseDTO:
#     agency = await agcy.Agency.from_uid(uid)
#     response = agency.to_dto()
#     return response
