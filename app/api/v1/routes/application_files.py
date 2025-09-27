from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.db.database import session_scope
from app.schemas.application_file import AdminUpdateApplicationFileRequestDTO
from app.services.application_file_service import ApplicationFileService

router = APIRouter()


@router.patch("/{file_id}")
async def update_application_file(
    file_id: int,
    request: AdminUpdateApplicationFileRequestDTO,
    db: Session = Depends(session_scope),
):
    service = ApplicationFileService(db)
    return service.update_application_file(file_id, request)


@router.delete("/{file_id}")
async def delete_application_file(
    file_id: int,
    db: Session = Depends(session_scope),
):
    service = ApplicationFileService(db)
    return service.delete_application_file(file_id)
