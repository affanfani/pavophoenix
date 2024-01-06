from fastapi import APIRouter, HTTPException, Depends

from ..models import agency as agcy

from ..middleware.jwt import verify_token
from ..models.systems import fp_settings

router = APIRouter()


@router.post("/")
async def post_agency(
    agency: agcy.NewAgencyDTO,
    token=Depends(verify_token)
    # jwt=Depends(
    #     assert_access_conditions(
    #         required_scopes=["post:agency"],
    #         required_claims=["agencyContactEmail"],
    #     )
    # ),
) -> agcy.AgencyResponseDTO:
    agency_exists = await agcy.Agency.does_exist(agency)
    if agency_exists is True:
        raise HTTPException(
            status_code=409,
            detail=f"Agency already exists",
        )

    new_agency = agcy.Agency.from_dto(agency)
    # if jwt.agencyContactEmail.upper() != new_agency.contact.email.upper():
    #     raise HTTPException(
    #         status_code=401,
    #         detail=f"agency contact email {jwt.agencyContactEmail} in JWT "
    #         f"does not match email {new_agency.contact.email} in JSON request",
    #     )

    response = await help_post_agency(new_agency)
    return response


@router.post("/raw")
async def post_agency_raw(agency: agcy.NewAgencyDTO) -> agcy.AgencyResponseDTO:
    new_agency = agcy.Agency.from_dto(agency)
    response = await help_post_agency(new_agency)
    return response


async def help_post_agency(new_agency: agcy.Agency) -> agcy.AgencyResponseDTO:
    # save new agency to database
    await new_agency.save_to_db()

    # TODO: commented out for testing. consider test/prod functionality.
    # # add new agency to Agile, and add their identifier to database
    # agile_connector = await fp_settings.Connector.from_agency(
    #     new_agency,
    #     provider_short_name="agile",
    # )
    # await agile_connector.create_agency()
    # await agile_connector.update_database()

    # create DTO and return it to calling application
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
