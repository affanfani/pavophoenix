from sqlalchemy.orm import Session
from app.schemas.application_file import AdminUpdateApplicationFileRequestDTO
from app.services.application import ApplicationService
from app.utils.constants import Constants
from app.utils.aws import generate_presigned_url
from app.repository.application_file_repository import ApplicationFileRepository        

from app.core.log import logger


class ApplicationFileService:
    
    def __init__(self, db: Session):
        self.db = db       
        self.application_file_repo = ApplicationFileRepository(db)
        self.app_service = ApplicationService(db)
    
      
    async def update_application_file(self, file_id: int, payload: AdminUpdateApplicationFileRequestDTO):
        logger.info(
            Constants.LOGGER_INFO_UPDATE_APPLICATION_FILE_SERVICE,
            extra={
                "file_id": file_id,
                "payload": payload.dict(exclude_none=True)
            }
        ) 
        if payload.url:
            # Extraer el object key
            s3_object_key = self.app_service.extract_s3_object_key_from_url(payload.url)
            
            # Try to generate a presigned URL, but don't fail if the file doesn't exist yet
            success = False
            
            try:
                if s3_object_key:
                    fresh_url = await generate_presigned_url(s3_object_key)
                    success = True 

                if not success:
                    logger.error(f"Failed to upload file to S3: {payload.url}")
                    return {"error": "File upload failed"}

            except Exception as e:
                logger.warning(
                    "Could not generate presigned URL",
                    extra={"s3_object_key": s3_object_key, "error": str(e)}
                )
                return {"error": "File upload failed"}
            
            if fresh_url:
                updated_data['url'] = fresh_url
             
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
    
    