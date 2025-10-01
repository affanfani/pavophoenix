from fastapi import APIRouter, Depends, UploadFile, File, Body
from sqlalchemy.orm import Session
from app.db.database import session_scope
from app.services.application_file_service import ApplicationFileService
from app.schemas.application_file import AdminUpdateApplicationFileRequestDTO

router = APIRouter()


@router.patch("/update-file/{file_id}")
async def replace_file(
    file_id: int,
    payload: AdminUpdateApplicationFileRequestDTO = Body(...),
    db: Session = Depends(session_scope),
):
    service = ApplicationFileService(db)
    return service.update_application_file(file_id, payload)


@router.delete("/{file_id}")
async def delete_application_file(
    file_id: int,
    db: Session = Depends(session_scope),
):
    service = ApplicationFileService(db)
    return service.delete_application_file(file_id)
