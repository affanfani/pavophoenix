from typing import Optional
from fastapi import HTTPException

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.s3_uploads import S3Uploads
from app.schemas.application import (
    AdminAddressIdDTO    
)
from app.core.log import logger       


class S3UploadsRepository:
    def __init__(self, db: Session):
        self.db = db


    async def get_s3_uploads_by_applicationuid(self, application_uid: str) -> Optional[List[dict]]:
        """
        Retrieves the latest version record for a given application UID.

        Args:
            application_uid (str): The unique identifier of the application.

        Returns:
            Optional[List[dict]]: A list of dictionaries containing the uploads related 
                                  to the given application_uid. If none found, returns None.
        """
        query = (
            select(S3Uploads)
            .where(S3Uploads.application_id == application_uid)
            .order_by(S3Uploads.uploaded_at.desc())
        )

        result = self.db.execute(query)
        uploads = result.scalars().all()

        if not uploads:
            return None

        return [
            {
                "id": upload.id,
                "filename": upload.filename,
                "s3_path": upload.s3_path,
                "file_type": upload.file_type,
                "application_id": upload.application_id,
                "quote_id": upload.quote_id,
                "entity_type": upload.entity_type,
                "entity_id": upload.entity_id,
                "uploaded_at": upload.uploaded_at,
                "uploaded_by": upload.uploaded_by,
                "meta_data": upload.meta_data,
            }
            for upload in uploads
        ]   
     