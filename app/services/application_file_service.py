from fastapi import UploadFile, HTTPException
from fastapi.encoders import jsonable_encoder
from sqlalchemy.orm import Session
from app.services.application import ApplicationService
from app.utils.exceptions import NotFoundException
from app.constants import constants
from app.utils.aws import generate_replace_presigned_url, replace_in_s3
from app.repository.application_file_repository import ApplicationFileRepository        

from app.core.log import logger


class ApplicationFileService:
    
    def __init__(self, db: Session):
        self.db = db       
        self.application_file_repo = ApplicationFileRepository(db)
        self.app_service = ApplicationService(db)
    
      
    async def replace_file(self, file_id: int, application_uid: str, file: UploadFile | None, name: str | None, type: str | None):
        logger.info(
            constants.LOGGER_INFO_UPDATE_APPLICATION_FILE_SERVICE,
            extra={"file_id": file_id}
        ) 
        
        updated_data = {}
       
        if name is not None:
            updated_data["name"] = name
        if type is not None:
            updated_data["type"] = type

        if file is not None:  
            target_key = name
            
            if not target_key:
                existing = self.application_file_repo.get_application_file(file_id)
                if not existing:
                    raise NotFoundException(f"ApplicationFile with id {file_id} not found")
                target_key = existing.name

            try:                
                await replace_in_s3(file, target_key)
                logger.info("File replaced in S3", extra={"bucket": "your-bucket", "key": target_key})
            except Exception as e:
                logger.error("Error replacing file in S3", extra={"error": str(e), "key": target_key})
                raise HTTPException(status_code=500, detail="Failed to replace file in S3")

            # Generate presigned URL
            try:
                fresh_url = await generate_replace_presigned_url(target_key, application_uid, type)
                if fresh_url:
                    updated_data["url"] = fresh_url
            except Exception as e:
                logger.warning(
                    "Could not generate presigned URL",
                    extra={"key": target_key, "error": str(e)}
                )
                raise HTTPException(
                    status_code=500,
                    detail="Failed to generate presigned URL"
                )    

        if not updated_data:
            logger.info(f"No fields to update for file {file_id}")
            return {"message": constants.MSG_NO_UPDATE}

        updated_file = self.application_file_repo.update_application_file(
            file_id, updated_data
        )
        return jsonable_encoder(updated_file)
            
    async def replace_file_pfa (self, filename: str, files: UploadFile):
        """
        Service for replacing a file in S3.
        
        Args:
            file (UploadFile): New file to upload.
            filename (str): Name of the existing file in S3 (key).
        """
        return await replace_in_s3(files, filename)    
        
    
    def delete_application_file(self, file_id: int):
        logger.info(
            constants.LOGGER_INFO_DELETE_APPLICATION_FILE_SERVICE,
            extra={"file_id": file_id}
        )
        return self.application_file_repo.delete_application_file(file_id)       
    
    