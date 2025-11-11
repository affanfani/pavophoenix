
from datetime import datetime, timezone
from typing import Optional
from fastapi import HTTPException

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.address import Address
from app.schemas.quote import UpdateQuoteDTO
import json
from app.constants import constants
from app.core.log import logger       


class AddressesRepository:
    def __init__(self, db: Session):
        self.db = db


    async def update_agency_details(self, address_uid: str, request) -> Optional[dict]:
        """
        Updates an existing address record in the database for a given address UID.

        This asynchronous method retrieves the address record by its unique identifier,
        applies the provided updates, commits the changes to the database, and returns
        the updated address details. If the address is not found, it returns None.

        Args:
            address_uid (str): The unique identifier (UID) of the address to update.
            request (UpdateAddressDTO | dict): The data transfer object or dictionary
                containing the updated address fields.

        Returns:
            Optional[dict]: A dictionary with the updated address details if successful,
            or None if the address record was not found.

        Raises:
            None directly, but database-related exceptions may occur if the transaction fails.
        """
        request_data = request.model_dump(exclude_none=True, exclude_unset=True) if hasattr(request, "model_dump") else request
        
        logger.info(
            constants.LOGGER_INFO_ADMIN_UPDATE_AGENCY,
            extra={
                "address_uid": address_uid,
                "request_data": request_data
            }
        ) 
        
        query = select(Address).where(
            Address.address_uid == address_uid,
            Address.deleted_at.is_(None)
        )

        result = self.db.execute(query)
        address = result.scalar_one_or_none()

        if not address:
            return None
                
        for key, value in request.items():
            setattr(address, key, value)
                
        if hasattr(address, "updated_at"):
            address.updated_at = datetime.now(timezone.utc)

        # Save changes
        self.db.add(address)
        self.db.commit()
        self.db.refresh(address)
        
        return {
            "address_uid": address.address_uid,
            "zip": address.zip,
            "city": address.city,
            "state": address.state,
            
        }        
