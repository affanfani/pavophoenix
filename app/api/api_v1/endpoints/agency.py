from fastapi import APIRouter, HTTPException, Depends

from ..models import agency as agcy
from ..models.systems import fp_settings

router = APIRouter()

@router.post("/")
@router.post("")
async def post_agency(
    agency: agcy.NewAgencyDTO,
) -> agcy.AgencyResponseDTO:
    agency_exists = await agcy.Agency.does_exist(agency)
    if agency_exists is True:
        raise HTTPException(
            status_code=409,
            detail=f"Agency already exists",
        )

    new_agency = agcy.Agency.from_dto(agency)

    response = await help_post_agency(new_agency)
    return response

@router.post("/raw", include_in_schema=False)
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

    await new_agency.add_to_blacklist()

    response = new_agency.to_dto()

    return response