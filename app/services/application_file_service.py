import locale
from datetime import datetime
from sqlalchemy import and_
from sqlalchemy.orm import Session
from app.models.application.application_file import ApplicationFile

from app.schemas.application_file import AdminUpdateApplicationFileRequestDTO
from app.utils.constants import Constants
from app.utils.exceptions import NotFoundException
from app.utils.aws import generate_presigned_url
from app.repository.application_file_repository import ApplicationFileRepository        

from app.core.log import logger


class ApplicationFileService:
    
    def __init__(self, db: Session):
        self.db = db       
        self.application_file_repo = ApplicationFileRepository(db)
    
        
    def update_application_file(self, file_id: int, payload: AdminUpdateApplicationFileRequestDTO):
        logger.info(
            Constants.LOGGER_INFO_UPDATE_APPLICATION_FILE_SERVICE,
            extra={
                "file_id": file_id,
                "payload": payload.dict(exclude_none=True)
            }
        ) 
        
        updated_data = {k: v for k, v in payload.dict().items() if v is not None}

        if not updated_data:
            logger.info(f"No fields to update for file {file_id}")
            return {"message": Constants.MSG_NO_UPDATE}

        return self.application_file_repo.update_application_file(file_id, updated_data)
    
    def delete_application_file(self, file_id: int):
        logger.info(
            Constants.LOGGER_INFO_DELETE_APPLICATION_FILE_SERVICE,
            extra={"file_id": file_id}
        )
        return self.application_file_repo.delete_application_file(file_id)       
    
    