
from datetime import datetime, timezone
from typing import Optional
from fastapi import HTTPException, status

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
        """
        Creates a new provider-agency assignment.

        Logs the request details, checks for an existing provider-agency assignment with the same `provider_uid` 
        and `agency_uid`, and raises a conflict error if one already exists. If no conflict, creates a new provider-agency 
        assignment in the database and returns the created details.

        Args:
            request (ProviderAgencyCreateRequestDTO): The data required to create a new provider-agency assignment.

        Returns:
            dict: The details of the newly created provider-agency assignment.

        Raises:
            HTTPException: 
                - 409 Conflict if a provider-agency assignment already exists.
                - 500 Internal Server Error for unexpected errors.
        """
        logger.info(
            constants.LOGGER_INFO_ADMIN_CREATE_PROVIDER_AGENCY,
            extra={
                "payload": request.model_dump(exclude_none=True, exclude_unset=True)
            }
        )
        
        try:
            existing_provider_agency = self.db.query(ProviderAgency).filter(
                ProviderAgency.provider_uid == request.provider_uid,
                ProviderAgency.agency_uid == request.agency_uid
            ).first()

            if existing_provider_agency:
                logger.warning("Provider agency assignment already exists.")
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="There is already an assignment for that supplier. If you wish, you can edit their details from the edit link."
                )
                     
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

        except HTTPException as e:
            logger.error(f"Conflict error: {str(e)}")
            raise e
        
        except Exception as e:
            logger.error(f"Error creating provider_agency: {str(e)}", exc_info=True)
            self.db.rollback()
            
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="An unexpected error occurred while processing your request. Please check the PavoAPI connection."
            )


    async def update_provider_agency_by_id(self, id: int, request: ProviderAgencyRequestDTO) -> Optional[dict]:
        """
        Updates the provider-agency assignment by its ID.

        Logs the request details, fetches the provider-agency record from the database, and updates the relevant fields 
        based on the provided data. Returns the updated provider-agency details.

        Args:
            id (int): The ID of the provider-agency assignment to update.
            request (ProviderAgencyRequestDTO): The data to update the provider-agency assignment with.

        Returns:
            dict: The updated provider-agency details (e.g., reference, username, password, finance_broker_fee_approval),
                or None if the provider-agency with the given ID was not found.

        Raises:
            Exception: If an unexpected error occurs while updating the provider-agency.
        """
        logger.info(
            constants.LOGGER_INFO_ADMIN_UPDATE_PROVIDER_AGENCY,
            extra={
                "id": id,
                "payload": request.model_dump(exclude_none=True, exclude_unset=True)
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
