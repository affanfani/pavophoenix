
from datetime import datetime, timezone
from typing import Optional
from fastapi import HTTPException

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.provider.provider_agency import ProviderAgency
from app.schemas.provider.provider_agency import ProviderAgencyCreateRequestDTO, ProviderAgencyRequestDTO
import json
from app.constants import constants
from app.core.log import logger       


class ProviderAgencyRepository:
    def __init__(self, db: Session):
        self.db = db

    
    async def create_provider_agency(self, request: ProviderAgencyCreateRequestDTO) -> dict:
        logger.info(
            constants.LOGGER_INFO_ADMIN_UPDATE_QUOTE_SERVICE,
            extra={
                "request": request.model_dump(exclude_none=True, exclude_unset=True)
            }
        )
        
        try:            
            data = request.model_dump(exclude_unset=True, exclude_none=True)
            
            new_provider_agency = ProviderAgency(**data)
           
            if hasattr(new_provider_agency, "created_at"):
                new_provider_agency.created_at = datetime.now(timezone.utc)
            if hasattr(new_provider_agency, "updated_at"):
                new_provider_agency.updated_at = datetime.now(timezone.utc)

            self.db.add(new_provider_agency)
            self.db.commit()
            self.db.refresh(new_provider_agency)
            
            return {
                "id": new_provider_agency.id,
                "provider_uid": new_provider_agency.provider_uid,
                "agency_uid": new_provider_agency.agency_uid,
                "reference": new_provider_agency.reference,
                "username": new_provider_agency.username,
                "password": new_provider_agency.password,
                "finance_broker_fee_approval": new_provider_agency.finance_broker_fee_approval,
                "deleted_at": new_provider_agency.deleted_at,
            }

        except Exception as e:
            logger.error(
                "Error creating provider_agency",
                extra={"error": str(e)}
            )
            self.db.rollback()
            raise e



    async def update_provider_agency_by_uids(self, id: int, request: ProviderAgencyRequestDTO) -> Optional[dict]:
        
        logger.info(
            constants.LOGGER_INFO_ADMIN_UPDATE_QUOTE_REPO,
            extra={
                "id": id,
                "request": request.model_dump(exclude_none=True, exclude_unset=True)
            }
        ) 
        
        try:
            query = (
                select(ProviderAgency)
                .where(
                    ProviderAgency.id == id,
                )    
            )

            result = self.db.execute(query)
            provider_agency = result.scalar_one_or_none()

            if not provider_agency:
                return None
            
            data = request.model_dump(exclude_none=True, exclude_unset=True)
            
            for field, value in data.items():
                if hasattr(provider_agency, field):
                    setattr(provider_agency, field, value)
                                        
                    
            provider_agency.updated_at = datetime.now(timezone.utc)
    
            # Save changes
            self.db.add(provider_agency)
            self.db.commit()
            self.db.refresh(provider_agency)
                    
            # Return the provider_agency updated like dict
            return {
                "reference": provider_agency.reference,
                "username": provider_agency.username,
                "password": provider_agency.password,
                "finance_broker_fee_approval": provider_agency.finance_broker_fee_approval,
            }        
                
        except Exception as e:
            logger.error(
                "Error updating provider_agency",
                extra={"id": id, "error": str(e)},
            )
            self.db.rollback()
            raise e   
