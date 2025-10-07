import os
from fastapi import HTTPException
from sqlalchemy.orm import Session
from datetime import datetime, timezone
from app.models.application.application_file import ApplicationFile
from app.schemas.application_file import AdminUpdateApplicationFileRequestDTO
from app.utils.exceptions import NotFoundException
from app.core.log import logger

class ApplicationFileRepository:

    def __init__(self, db: Session):
        self.db = db        
    
    def get_application_file(self, file_id: int):
        """
        Retrieves an application file record by its ID.

        Args:
            file_id (int): ID of the application file.

        Returns:
            ApplicationFile | None: The file record if found, otherwise None.
        """
        file = self.db.query(ApplicationFile).get(file_id)
        if not file:
            return None
        return file

    def update_application_file(self, file_id: int, payload: AdminUpdateApplicationFileRequestDTO):
        """
        Updates an application file record in the database and constructs its S3 URL if provided.

        Args:
            file_id (int): ID of the application file to update.
            payload (AdminUpdateApplicationFileRequestDTO): Object containing optional fields to update:
                - name: New file name.
                - type: File category/type.
                - url: Relative S3 key for the file.

        Returns:
            dict: Confirmation message and updated file information.

        Raises:
            HTTPException: If the file with the given ID is not found.
        """
        logger.info(
            "Updating application file in DB", 
            extra={
                "file_id": file_id, 
                "payload": payload.dict()
            }
        )
        
        AWS_REGION = os.environ.get("AWS_REGION", "us-east-1")
        BUCKET_NAME = os.environ.get("AWS_ACCESS_S3_BUCKET")
        
        file_record = self.db.query(ApplicationFile).filter(ApplicationFile.id == file_id).first()
        
        if not file_record:
            logger.error(f"File with id {file_id} not found")
            raise HTTPException(status_code=404, detail="File not found")
        
        if payload.name is not None:
            file_record.name = payload.name
        if payload.type is not None:
            file_record.type = payload.type
        if payload.url is not None:
            file_record.url = f"https://{BUCKET_NAME}.s3.{AWS_REGION}.amazonaws.com/{payload.url}"

        self.db.commit()
        self.db.refresh(file_record)

        logger.info(f"File updated successfully", extra={"file_id": file_id})
        return {
            "message": "File updated successfully", 
            "file": {
                "id": file_record.id,
                "name": file_record.name,
                "type": file_record.type,
                "url": file_record.url
            }
        }    

    def delete_application_file(self, file_id: int):
        """
        Marks an application file as deleted by setting the `deleted_at` timestamp.

        Args:
            file_id (int): ID of the application file to mark as deleted.

        Returns:
            dict: Confirmation message indicating the file was deleted.

        Raises:
            NotFoundException: If no file with the given ID exists.
        """
        file = self.db.get(ApplicationFile, file_id)
        if not file:
            raise NotFoundException(f"ApplicationFile with id {file_id} not found")
        
        file.deleted_at = datetime.now(timezone.utc)
        self.db.add(file)
        self.db.commit()
        self.db.refresh(file)

        logger.info(
            f"ApplicationFile {file_id} marked as deleted",
            extra={"file_id": file_id}
        )
        return {"message": "File deleted successfully"}