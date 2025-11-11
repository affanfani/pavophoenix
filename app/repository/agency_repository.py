
from datetime import datetime, timezone
from typing import Optional
from fastapi import HTTPException

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.agency import Agency
from app.schemas.quote import UpdateQuoteDTO
import json
from app.constants import constants
from app.core.log import logger       


class AgencyRepository:
    def __init__(self, db: Session):
        self.db = db


    async def update_agency_details(self, agency_uid: str, name: str) -> Optional[dict]:
        """
        Updates an existing agency record in the database with the provided details.

        This method retrieves the agency by its internal ID, updates only the provided
        fields (excluding unset or None values), commits the changes to the database,
        and returns the updated agency data as a dictionary.

        Args:
            agency_id (int): The internal database ID of the agency to update.
            request (UpdateAgencyDetailsDTO): A data transfer object containing
                the updated agency fields.

        Returns:
            dict | None: A dictionary with the updated agency details if the update
                is successful, or None if the agency does not exist.

        Raises:
            None directly, but SQLAlchemy may raise exceptions if the transaction fails.
        """
        logger.info(
            constants.LOGGER_INFO_ADMIN_UPDATE_AGENCY,
            extra={
                "agency_uid": agency_uid,
                "agency_name": name
            }
        ) 
        
        query = select(Agency).where(
            Agency.agency_uid == agency_uid,
            Agency.deleted_at.is_(None)
        )

        result = self.db.execute(query)
        agency = result.scalar_one_or_none()

        if not agency:
            return None
                
        agency.name = name
                
        if hasattr(agency, "updated_at"):
            agency.updated_at = datetime.now(timezone.utc)

        # Save changes
        self.db.add(agency)
        self.db.commit()
        self.db.refresh(agency)
        
        return {
            "name": agency.name,
            "mailing_address_uid": agency.mailing_address_uid
        } 
