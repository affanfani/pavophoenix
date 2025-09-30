from sqlalchemy.orm import Session
from datetime import datetime, timezone
from app.models.application.application_file import ApplicationFile
from app.utils.exceptions import NotFoundException
from app.core.log import logger

class ApplicationFileRepository:

    def __init__(self, db: Session):
        self.db = db

    
    def get_application_file(self, file_id: int):
        file = self.db.query(ApplicationFile).get(file_id)
        if not file:
            return None
        return file

    def update_application_file(self, file_id: int, updated_data: dict):
        file = self.db.query(ApplicationFile).get(file_id)
        if not file:
            raise NotFoundException(f"ApplicationFile with id {file_id} not found")

        for key, value in updated_data.items():
            if hasattr(file, key):
                setattr(file, key, value)

        self.db.commit()
        self.db.refresh(file)
        logger.info(f"ApplicationFile {file_id} updated successfully")
        return file

    def delete_application_file(self, file_id: int):
        file = self.db.query(ApplicationFile).get(file_id)
        if not file:
            raise NotFoundException(f"ApplicationFile with id {file_id} not found")
        
        file.deleted_at = datetime.now(timezone.utc)
        self.db.commit()
        self.db.refresh(file)

        logger.info(
            f"ApplicationFile {file_id} marked as deleted",
            extra={"file_id": file_id}
        )
        return {"message": "File deleted successfully"}