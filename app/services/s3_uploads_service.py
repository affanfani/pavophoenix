from sqlalchemy.orm import Session
from app.constants import constants
from app.repository.s3_uploads_repository import S3UploadsRepository
from app.core.log import logger


class S3UploadsService:
    
    def __init__(self, db: Session):
        self.db = db       
        self.s3_upload_repo = S3UploadsRepository(db)
    
        
    def get_s3_uploads_by_applicationuid(self, application_uid: str):
        logger.info(
            constants.LOGGER_INFO_GET_S3_UPLOADS_SERVICE,
            extra={"application_uid": application_uid}
        ) 
        
        return self.s3_upload_repo.get_s3_uploads_by_applicationuid(application_uid)
       
       
    
    