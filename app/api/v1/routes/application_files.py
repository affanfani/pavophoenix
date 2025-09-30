from fastapi import APIRouter, Depends, UploadFile, File, Form
from sqlalchemy.orm import Session
from app.db.database import session_scope
from app.services.application_file_service import ApplicationFileService

router = APIRouter()


@router.patch("/replace-file/{file_id}/applicationUid/{application_uid}")
async def replace_file(
    file_id: int,
    application_uid: str,
    file: UploadFile | None = File(None),
    name: str | None = Form(None),
    type: str | None = Form(None),
    db: Session = Depends(session_scope),
):
    service = ApplicationFileService(db)
    return await service.replace_file(file_id, application_uid, file, name, type)


@router.put("/replace-file-pfa")
async def replace_file_pfa(
    filename: str,
    files: UploadFile = File(...),
    db: Session = Depends(session_scope),
):
    service = ApplicationFileService(db)
    return service.replace_file_pfa(filename, files)


@router.delete("/{file_id}")
async def delete_application_file(
    file_id: int,
    db: Session = Depends(session_scope),
):
    service = ApplicationFileService(db)
    return service.delete_application_file(file_id)
