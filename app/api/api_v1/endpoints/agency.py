from fastapi import APIRouter, Depends, HTTPException

from ..models import agency as agcy
from ..middleware.jwt import assert_access_conditions

router = APIRouter()


@router.post("/")
async def post_agency(
    agency: agcy.NewAgencyDTO,
    jwt=Depends(
        assert_access_conditions(
            required_scopes=["post:agency"],
            required_claims=["agencyContactEmail"],
        )
    ),
) -> agcy.AgencyResponseDTO:
    new_agency = agcy.Agency.from_dto(agency)
    if jwt.agencyContactEmail.upper() != new_agency.contact.email.upper():
        raise HTTPException(
            status_code=401,
            detail=f"agency contact email {jwt.agencyContactEmail} in JWT "
            f"does not match email {new_agency.contact.email} in JSON request",
        )

    # TODO add agency to Agile, and add Agile identifier to database
    await new_agency.save_to_db()
    response = new_agency.to_dto()
    return response


# @router.get("/{uid}")
# async def get_agency(
#     uid: str,
#     jwt=assert_access_conditions(
#         required_scopes=["get:agency"],
#         required_claims=["agencyUID"],
#     ),
# ) -> agcy.AgencyResponseDTO:
#     if jwt.agencyUID != uid:
#         raise HTTPException(
#             status_code=401,
#             detail=f"agency UID {jwt.agencyUID} in JWT does not match UID {uid} in path parameter",
#         )
#
#     agency = await agcy.Agency.from_uid(uid)
#     response = agency.to_dto()
#     return response
