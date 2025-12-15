from fastapi import APIRouter, Depends, Response, status, HTTPException
from sqlalchemy.orm import Session
from app.core.middleware.oauth import require_scopes
from app.db.database import session_scope
from app.utils.aws import generate_presigned_url

from app.schemas.application import ApplicationResponseDTO, SendQuoteRequestDTO , ApplicationRequestDTO, EndorsementRequestDTO, ApplicationListRequestDTO, PatchApplicationStatusDTO, RenewQuoteRequest, ApplicationFileRequestDTO, ApplicationFileUpdateRequestDTO,ApplicationNoteCreateDTO,DeleteNoteRequest,ApplicationDisbursementDTO, DeleteDisbursementRequest, ApplicationFilesListResponseDTO
from app.schemas.insured import InsuredDTO
from app.services.application import ApplicationService
from app.services.endorsement import EndorsementService
from app.services.quote import QuoteService
from app.core.log import logger


router = APIRouter()

@router.get("/list")
@router.get("/list/")
async def list_applications(
    request: ApplicationListRequestDTO,
    db: Session = Depends(session_scope),
    _=Depends(require_scopes(["list:applications", "*:api"]))
):
    application_service = ApplicationService(db)
    
    return await application_service.list(request)

@router.get("/details/{application_uid}")
async def get_application_uid(
    application_uid: str,
    db: Session = Depends(session_scope),
    _=Depends(require_scopes(["get:application_uid", "*:api"]))
):
    """
    Retrieve application details by UID.

    This endpoint fetches detailed information for a specific application 
    by calling the corresponding service function. It requires an access 
    token with the `get:application_uid` scope or a wildcard (`*:api`).

    Args:
        application_uid (str): Unique identifier of the application to retrieve.
        db (Session): SQLAlchemy database session dependency.
        _ (Any): Dependency for OAuth2 scope-based access control.

    Returns:
        JSONResponse: A JSON object containing the application details.

    Raises:
        HTTPException: If the user is unauthorized or there is an error during 
                       the API call to Phoenix or database access.
    """
    application_service = ApplicationService(db)
    
    return await application_service.get_application_uid(application_uid)

@router.get("/{application_uid}")
@router.get("/{application_uid}/")
@router.get("/{application_uid}")
async def get_application(
    application_uid: str,
    db: Session = Depends(session_scope),
    _=Depends(require_scopes(["get:application", "*:api"]))
):
    """Get application details"""
    if not application_uid or application_uid == "null":
        raise HTTPException(
            status_code=400,
            detail="Invalid application ID. Application ID cannot be null."
        )
        
    application_service = ApplicationService(db)
    return await application_service.get(application_uid)

@router.post("", response_model=ApplicationResponseDTO)
@router.post("/", response_model=ApplicationResponseDTO)
async def post_application(
    application: ApplicationRequestDTO,
    db: Session = Depends(session_scope),
    _=Depends(require_scopes(["post:application", "*:api"]))
):
    application_service = ApplicationService(db, application)
    
    result = await application_service.create()
    return result

@router.put("")
@router.put("/")
async def update_application(
    application: ApplicationRequestDTO,
    db: Session = Depends(session_scope),
    _=Depends(require_scopes(["put:application", "*:api"]))
):
    application_service = ApplicationService(db, application)
    
    # Updating the application will create a new version of the application
    return await application_service.create()


@router.post("/requote")
@router.post("/requote/")
async def update_application_for_create_new_quote(
    application: ApplicationRequestDTO,
    db: Session = Depends(session_scope),
    _=Depends(require_scopes(["put:application", "*:api"]))
):
    
    logger.info(
        "Requoting application",    
        extra={"application": application}) 
    
    application_service = ApplicationService(db, application)
    
    # Updating the application will create a new version of the application
    return await application_service.create()

@router.patch("/status")
@router.patch("/status/")
async def patch_application(
    status_data: PatchApplicationStatusDTO,
    db: Session = Depends(session_scope),
    _=Depends(require_scopes(["patch:application", "patch:application_status", "*:api"]))
):
    application_service = ApplicationService(db)
    
    await application_service.update_status(status_data.uid, status_data.status)

    return Response(status_code=status.HTTP_204_NO_CONTENT)

@router.patch("/update_status")
@router.patch("/update_status/")
async def update_application_status(
    status_data: PatchApplicationStatusDTO,
    db: Session = Depends(session_scope),
    _=Depends(require_scopes(["patch:application", "patch:application_status", "*:api"]))
):
    application_service = ApplicationService(db)

    await application_service.update_status(status_data.uid, status_data.status)

    return Response(status_code=status.HTTP_204_NO_CONTENT)

@router.post("/{application_uid}/endorsement")
@router.post("/{application_uid}/endorsement/")
async def post_application(
    application_uid: str,
    endorsement: EndorsementRequestDTO,
    db: Session = Depends(session_scope),
    _=Depends(require_scopes(["post:endorsement", "*:api"]))
):
    endorsement_service = EndorsementService(db, endorsement)
    
    return await endorsement_service.create(application_uid)

@router.put("/{application_uid}/endorsement/{endorsement_uid}")
@router.put("/{application_uid}/endorsement/{endorsement_uid}/")
async def update_application(
    application_uid: str,
    endorsement_uid : str,
    endorsement: EndorsementRequestDTO,
    db: Session = Depends(session_scope),
    _=Depends(require_scopes(["post:endorsement", "*:api"]))
):
    endorsement_service = EndorsementService(db, endorsement)
    
    return await endorsement_service.update(application_uid , endorsement_uid)

@router.post("/{application_uid}/sendquotes")
@router.post("/{application_uid}/sendquotes/")
async def post_application(
    application_uid: str,
    data: SendQuoteRequestDTO,
    db: Session = Depends(session_scope),
    _=Depends(require_scopes(["post:send_quotes", "*:api"]))
):
    application_service = ApplicationService(db)
    
    await application_service.send_quotes(application_uid, data.email)

    return Response(status_code=status.HTTP_204_NO_CONTENT)

@router.post("/{application_uid}/renew-quote")
@router.post("/{application_uid}/renew-quote/")
async def refresh_quote_for_provider(
    application_uid: str,
    request: RenewQuoteRequest,
    db: Session = Depends(session_scope)
):
    quote_service = QuoteService(db)
    
    new_quote = await quote_service.renew_provider_quote(application_uid, request.provider_short_name)
    
    if not new_quote:
        return {"message": "No details found for this provider in the application."}
    
    return {"message": "Quote renewed successfully", "quote": new_quote}

@router.get("/{application_uid}/files")
async def get_application_files(
    application_uid: str,
    db: Session = Depends(session_scope)
):
    """Get files associated with an application"""
    if not application_uid or application_uid == "null":
        return ApplicationFilesListResponseDTO(count=0, files=[])
        
    application_service = ApplicationService(db)
    return await application_service.get_files(application_uid=application_uid)

@router.post("/files")
async def save_application_files(
    file: ApplicationFileRequestDTO,
    db: Session = Depends(session_scope)
):
    application_service = ApplicationService(db)

    return await application_service.save_file(file_data=file)
    
@router.delete("/files/{file_id}")
async def delete_application_file(
    file_id: int,
    db: Session = Depends(session_scope)
):
    application_service = ApplicationService(db)

    return application_service.delete_file(file_id)

@router.patch("/files/{file_id}")
async def update_file_status(
    file_id: int,
    request: ApplicationFileUpdateRequestDTO,
    db: Session = Depends(session_scope)
):
    application_service = ApplicationService(db)
    return application_service.update_application_file_type(file_id, request.file_type)


@router.patch("/{insured_uid}")
async def update_application_details(
    insured_uid: str,
    application: InsuredDTO,
    db: Session = Depends(session_scope),
    _=Depends(require_scopes(["put:application", "*:api"]))
):
    """
    Updates the details of an application for a specific insured user.
    Args:
        insured_uid (str): The unique identifier of the insured user whose application details are to be updated.
        application (ApplicationRequestDTO): The data transfer object containing the updated application details.
        db (Session): The database session dependency.
        _ (Any): Dependency to enforce required scopes for authorization 
            (e.g., "put:application" or "*:api").
    Returns:
        dict: The updated application details after the operation is completed.
    Raises:
        HTTPException: If the update operation fails or the insured user is not found.
    """
    application_service = ApplicationService(db)
    
    return  application_service.update_application_details(insured_uid, application)

@router.post("/notes")
async def post_application_note(
    note_data: ApplicationNoteCreateDTO, 
    db: Session = Depends(session_scope),
    _=Depends(require_scopes(["post:application_notes", "*:api"]))
):
    application_service = ApplicationService(db)
    
    # Call service method to create a new note
    new_note = await application_service.create_application_note(note_data)
    
    return new_note

@router.get("/{application_uid}/notes")
async def get_application_notes(
    application_uid: str,  
    db: Session = Depends(session_scope),
    _=Depends(require_scopes(["get:application_notes", "*:api"]))
):
    application_service = ApplicationService(db)
    
    notes = await application_service.get_application_notes(application_uid)
    
    return {"notes": notes}

@router.delete("/notes/{note_id}")
async def delete_application_note(
    note_id: int,  
    name_data: DeleteNoteRequest,  
    db: Session = Depends(session_scope),
    _=Depends(require_scopes(["delete:application_notes", "*:api"]))
):
    application_service = ApplicationService(db)
    
    await application_service.delete_application_note(note_id, name_data.user_id)
    
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/disbursement")
async def post_application_disbursement(
    disbursement_data: ApplicationDisbursementDTO, 
    db: Session = Depends(session_scope),
    _=Depends(require_scopes(["post:application_disbursements", "*:api"]))
):
    """
    Endpoint for creating a new application disbursement.

    This function processes the disbursement data and creates a new disbursement record 
    for the application associated with the provided data.

    Args:
        disbursement_data (ApplicationDisbursementDTO): The disbursement data to be created.
        db (Session): The database session to interact with the database.
        _ (Any): Dependency for checking user permissions.

    Returns:
        new_disbursement (ApplicationDisbursement): The created disbursement record.

    Raises:
        HTTPException: If there are errors while processing the disbursement creation.
    """
    application_service = ApplicationService(db)

    # Create disbursement (no email or UID validation)
    new_disbursement = await application_service.create_application_disbursement(disbursement_data)
    
    return new_disbursement

@router.get("/{application_uid}/disbursement")
async def get_application_disbursements(
    application_uid: str,
    db: Session = Depends(session_scope),
    _=Depends(require_scopes(["get:application_disbursements", "*:api"]))
):
    """
    Endpoint for retrieving all disbursements associated with a specific application.

    This function fetches the list of disbursements related to the provided application UID.
    The disbursements are ordered by the created date in descending order.

    Args:
        application_uid (str): The unique identifier of the application whose disbursements are to be fetched.
        db (Session): The database session dependency to interact with the database.
        _ (Any): Dependency for checking user permissions (e.g., "get:application_disbursements" or "*:api").

    Returns:
        disbursements (List[ApplicationDisbursement]): A list of disbursement records related to the application.

    Raises:
        HTTPException: If the application is not found or if there are any issues during data retrieval.
    """
    application_service = ApplicationService(db)

    disbursements = await application_service.get_application_disbursements(application_uid)

    return  disbursements

@router.put("/disbursement/{disbursement_id}")
async def update_application_disbursement(
    disbursement_id: int,
    disbursement_data: ApplicationDisbursementDTO, 
    db: Session = Depends(session_scope),
    _=Depends(require_scopes(["put:application_disbursements", "*:api"]))
):
    """
    Endpoint to update an existing application disbursement.

    This function updates the disbursement record identified by `disbursement_id`
    with the provided disbursement data.

    Args:
        disbursement_id (int): The ID of the disbursement to update.
        disbursement_data (ApplicationDisbursementDTO): The updated disbursement data.
        db (Session): Database session.
        _ (Any): Dependency for checking user permissions.

    Returns:
        ApplicationDisbursement: The updated disbursement record.

    Raises:
        HTTPException: If the disbursement with the given ID is not found.
    """
    application_service = ApplicationService(db)

    updated_disbursement = await application_service.update_application_disbursement(
        disbursement_id, disbursement_data
    )
    if not updated_disbursement:
        raise HTTPException(status_code=404, detail="Disbursement not found")

    return updated_disbursement

@router.delete("/disbursement/{disbursement_id}")
async def delete_application_note(
    disbursement_id: int,  
    name_data: DeleteDisbursementRequest,  
    db: Session = Depends(session_scope),
    _=Depends(require_scopes(["delete:application_notes", "*:api"]))
):
    """
    Endpoint for deleting a specific application disbursement.

    This function soft deletes a disbursement record from the database, marking it with a deletion timestamp and the 
    user ID of the person who deleted it.

    Args:
        disbursement_id (int): The unique identifier of the disbursement to be deleted.
        name_data (DeleteDisbursementRequest): The request data containing the user ID who is performing the deletion.
        db (Session): The database session dependency to interact with the database.
        _ (Any): Dependency for checking user permissions (e.g., "delete:application_notes" or "*:api").

    Returns:
        Response: A response with a 204 status code indicating successful deletion.

    Raises:
        HTTPException: If the disbursement is not found or has already been deleted.
    """
    application_service = ApplicationService(db)
    
    await application_service.delete_application_disbursements(disbursement_id, name_data.user_id)
    
    return Response(status_code=status.HTTP_204_NO_CONTENT)

@router.get("/{application_uid}/files/{file_id}/presigned-url")
async def get_file_presigned_url(
    application_uid: str,
    file_id: int,
    db: Session = Depends(session_scope),
    _=Depends(require_scopes(["get:application", "*:api"]))
):
    """
    Generate a AWS S3 presigned URL for viewing a specific file.
    This endpoint should be called when the user clicks the view button in portal-web
    """
    if not application_uid or application_uid == "null":
        raise HTTPException(
            status_code=400,
            detail="Invalid application ID"
        )

    application_service = ApplicationService(db)
    
    # Get the file from database
    file = application_service.get_file_by_id(file_id)
    if not file:
        raise HTTPException(
            status_code=404,
            detail="File not found"
        )
        
    # Verify file belongs to the application
    if str(file.application.application_uid) != application_uid:
        raise HTTPException(
            status_code=403,
            detail=f"File does not belong to this application: {file.application.application_uid} != {application_uid}"
        )
    
    # Generate presigned URL
    presigned_url = await generate_presigned_url(file.url)
    if not presigned_url:
        raise HTTPException(
            status_code=404,
            detail=f"File not found in storage: {file.url}"
        )
    
    return {"url": presigned_url}

@router.delete("/endorsement/{endorsement_uid}")
async def delete_application_endorsement(
    endorsement_uid: str,  
    db: Session = Depends(session_scope),
    _=Depends(require_scopes(["delete:application_notes", "*:api"]))
):
    
    application_service = ApplicationService(db)
    
    await application_service.delete_application_endorsement(endorsement_uid)
    
    return Response(status_code=status.HTTP_204_NO_CONTENT)
