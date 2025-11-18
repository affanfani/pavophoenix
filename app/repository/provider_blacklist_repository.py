
from datetime import datetime, timezone
from typing import Optional
from fastapi import HTTPException

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.provider.provider_blacklist import ProviderBlacklist
from app.schemas.provider.provider_blacklist import ProviderBlacklistCreateRequestDTO, ProviderBlacklistRequestDTO
import json
from app.constants import constants
from app.core.log import logger       


class ProviderBlacklistRepository:
    def __init__(self, db: Session):
        self.db = db

    
    async def create_provider_blacklist(self, request: ProviderBlacklistCreateRequestDTO) -> dict:
        logger.info(
            constants.LOGGER_INFO_ADMIN_UPDATE_QUOTE_SERVICE,
            extra={
                "request": request.model_dump(exclude_none=True, exclude_unset=True)
            }
        )
        
        try:            
            data = request.model_dump(exclude_unset=True, exclude_none=True)
            
            new_provider_blacklist = ProviderBlacklist(**data)
           
            if hasattr(new_provider_blacklist, "created_at"):
                new_provider_blacklist.created_at = datetime.now(timezone.utc)
            if hasattr(new_provider_blacklist, "updated_at"):
                new_provider_blacklist.updated_at = datetime.now(timezone.utc)

            self.db.add(new_provider_blacklist)
            self.db.commit()
            self.db.refresh(new_provider_blacklist)
            
            return {
                "id": new_provider_blacklist.id,
                "provider_uid": new_provider_blacklist.provider_uid,
                "record_uid": new_provider_blacklist.record_uid,
               
            }

        except Exception as e:
            logger.error(
                "Error creating provider_blacklist",
                extra={"error": str(e)}
            )
            self.db.rollback()
            raise e


    async def update_provider_blacklist_by_id(self, id: int, request: ProviderBlacklistRequestDTO) -> Optional[dict]:
        
        logger.info(
            constants.LOGGER_INFO_ADMIN_UPDATE_QUOTE_REPO,
            extra={
                "id": id,
                "request": request.model_dump(exclude_none=True, exclude_unset=True)
            }
        ) 
        
        try:
            query = (
                select(ProviderBlacklist)
                .where(
                    ProviderBlacklist.id == id,
                )    
            )

            result = self.db.execute(query)
            provider_blacklist = result.scalar_one_or_none()

            if not provider_blacklist:
                return None
            
            data = request.model_dump(exclude_none=True, exclude_unset=True)
            
            for field, value in data.items():
                if hasattr(provider_blacklist, field):
                    setattr(provider_blacklist, field, value)
                                        
                    
            provider_blacklist.updated_at = datetime.now(timezone.utc)
    
            # Save changes
            self.db.add(provider_blacklist)
            self.db.commit()
            self.db.refresh(provider_blacklist)
                    
            # Return the provider_blacklist updated like dict
            return {
                "provider_uid": provider_blacklist.provider_uid,
                "record_uid": provider_blacklist.record_uid,
                "deleted_at": provider_blacklist.deleted_at
            }        
                
        except Exception as e:
            logger.error(
                "Error updating provider_blacklist",
                extra={"id": id, "error": str(e)},
            )
            self.db.rollback()
            raise e   
