from fastapi import APIRouter, HTTPException
from app.api.api_v1.db.NewApplication import create_new_application

from app.api.api_v1.models.NewApplication import NewApplication
from app.utils.models import PatchApplication, ResponseApplication

router = APIRouter()

# All response here can be the same.


@router.post("/")
async def post_application(application: NewApplication) -> ResponseApplication:
    new_application = create_new_application(application)
    print("transformed application: ", new_application.json(indent=4))

    # Some resources must be created beforehand:
    # Partner - we do this ourselves won't be an endpoint for this.
    # GA, if applicable (has to be created before the agency is created, if the agency is related to one)
    # Agency - we do ourselves for now endpoint just for us but its not actually required for client.
    # Intermediaries - we do ourselves for now endpoint just for us but its not actually required for client.
    # Carrier - we do ourselves for now endpoint just for us but its not actually required for client.

    # Things this endpoint might create (write to db)
    # Insured - sometimes new one created (if not found) or we return with existing one. We do not patch via here.
    # Quotes - depending on if anything come back from the provider
    # Policies - depending on if Dais submits with a policy.
    #   Policies will always be new so we will create them if provided.
    # Application
    # pleaseVerify - please add a little context about this still dont quite have head around it.
    # If we attach please verify it essentially means there is more for the frontend to provide us with in the future ideally via a policy patch providing relevant information
    #

    #  partner: Optional[str]  # we may have some free-floating agencies later
    # agency: str

    # Need a slice of logic in here eventually that determines which quote providers we hit and potentially even how many
    # Different quotes we want from each one.

    if not new_application.uid:
        raise HTTPException(
            status_code=500, detail="No UID was set for the application"
        )

    response = ResponseApplication.create_response(new_application)
    return response


@router.patch("/{uid}")
async def patch_application(uid: str, application: dict) -> ResponseApplication:
    # Has to effectively go through the process of creating a new application
    # First gets the existing application if found otherwise errors
    # Creates an instance of application from existing data then applies patched data on top of it
    # Prior to applying patched data on top of it need to make sure that each field is valid.
    # Remembering that we don't patch any child objects, we either create or delete them.
    # Example case a patch is submitted but a general agency is changed - what do we do
    # Example case a patch is submitted but only one FIELD is different in the new General agency but with an existing UID is submitted for the General Agency.
    # Please explicitly define what needs to happen with the other relational fields too.

    # workaround, since I accidentally included UID in the class itself
    patch_application = PatchApplication(uid=uid, **application)
    response = ResponseApplication.create_response(patch_application)
    return response


@router.get("/{uid}")
async def get_application(uid: str) -> ResponseApplication:
    # We love this one because its just a lookup - PHEW
    # because of the way I've put all the DB code into the class definitions
    # the easiest way to pull all the application details is with a PatchApplication object
    interim = PatchApplication(uid=uid)
    response = ResponseApplication.create_response(interim)
    return response
