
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
