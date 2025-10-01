from fastapi import UploadFile, HTTPException
from sqlalchemy.orm import Session
from app.services.application import ApplicationService
from app.schemas.application_file import AdminUpdateApplicationFileRequestDTO
from app.constants import constants
from app.repository.application_file_repository import ApplicationFileRepository
import base64
from fastapi.responses import JSONResponse
from fastapi.encoders import jsonable_encoder
import json
from app.core.log import logger


class ApplicationFileService:
    
    def __init__(self, db: Session):
        self.db = db       
        self.application_file_repo = ApplicationFileRepository(db)
        self.app_service = ApplicationService(db)
    
        
    def update_application_file(self, file_id: int, payload: AdminUpdateApplicationFileRequestDTO):
        logger.info(
            constants.LOGGER_INFO_UPDATE_APPLICATION_FILE_SERVICE,
            extra={"file_id": file_id}
        ) 
        
        return self.application_file_repo.update_application_file(file_id, payload)
       
        
    def delete_application_file(self, file_id: int):
        logger.info(
            constants.LOGGER_INFO_DELETE_APPLICATION_FILE_SERVICE,
            extra={"file_id": file_id}
        )
        return self.application_file_repo.delete_application_file(file_id)       
    
    