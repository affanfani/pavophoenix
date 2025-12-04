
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
        """
        Creates a new provider-blacklist record in the database.

        Logs the creation request details and attempts to create a new provider-blacklist record
        in the database. If successful, returns the details of the newly created record.
        If an error occurs during the creation process, an exception is raised and logged.

        Args:
            request (ProviderBlacklistCreateRequestDTO): The data transfer object containing the information
                                                        to create a new provider-blacklist record.

        Returns:
            dict: The details of the newly created provider-blacklist record.

        Raises:
            Exception: If an error occurs during the creation of the provider-blacklist record.
        """
        logger.info(
            constants.LOGGER_INFO_ADMIN_CREATE_PROVIDER_BLACKLIST,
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
                "deleted_at": new_provider_blacklist.deleted_at,
            }

        except Exception as e:
            logger.error(
                "Error creating provider_blacklist",
                extra={"error": str(e)}
            )
            self.db.rollback()
            raise e


    async def update_provider_blacklist_by_id(self, id: int, request: ProviderBlacklistRequestDTO) -> Optional[dict]:
        """
        Updates an existing provider-blacklist record by its ID.

        This function attempts to update the provider-blacklist record identified by the given `id`.
        If the record is found, it applies the changes from the provided `request` object, including updating the
        `deleted_at` and `updated_at` fields, and saves the changes to the database.

        Args:
            id (int): The ID of the provider-blacklist record to update.
            request (ProviderBlacklistRequestDTO): The data transfer object containing the fields to update.

        Returns:
            Optional[dict]: A dictionary containing the updated provider-blacklist record if successful,
                            or `None` if the record was not found.

        Raises:
            Exception: If an error occurs while updating the provider-blacklist record.
        """
        logger.info(
            constants.LOGGER_INFO_ADMIN_UPDATE_PROVIDER_BLACKLIST,
            extra={
                "id": id,
                "request": request.model_dump(exclude_none=True, exclude_unset=True)
            }
        ) 
        
        try:
            provider_blacklist = self.db.query(ProviderBlacklist).filter(ProviderBlacklist.id == id).one_or_none()

            if not provider_blacklist:
                return None
            
            if 'deleted_at' in request.model_dump(exclude_unset=False):
                provider_blacklist.deleted_at = request.deleted_at
                
                    
            provider_blacklist.updated_at = datetime.now(timezone.utc)
    
            # Save changes
            self.db.commit()
            self.db.refresh(provider_blacklist)
                    
            # Return the provider_blacklist updated like dict
            return {
                "id": provider_blacklist.id,
                "provider_uid": provider_blacklist.provider_uid,
                "record_uid": provider_blacklist.record_uid,
                "deleted_at": provider_blacklist.deleted_at,
            }        
                
        except Exception as e:
            logger.error(
                "Error updating provider_blacklist",
                extra={"id": id, "error": str(e)},
            )
            self.db.rollback()
            raise e   
        
    async def delete_provider_blacklist_by_provider_uid(self, provider_uid: str, record_uid: str):
        """
        Deletes a provider blacklist record by matching `provider_uid` and `record_uid`.

        This function attempts to delete a provider blacklist record from the database using the provided 
        `provider_uid` and `record_uid`. If the record is found, it will be deleted, and the changes will be 
        committed to the database. If no matching record is found, the function returns `None`.

        Args:
            provider_uid (str): The unique identifier of the provider.
            record_uid (str): The unique record identifier for the blacklist entry.

        Returns:
            dict: A dictionary indicating that the record was deleted, with a key `"deleted"` set to `True`.
                Returns `None` if no matching record was found.
        """
        logger.info(
            constants.LOGGER_INFO_ADMIN_DELETE_PROVIDER_BLACKLIST,
            extra={
                "provider_uid": provider_uid,
                "record_uid": record_uid
            }
        ) 
        try:
            record = (
                self.db.query(ProviderBlacklist)
                .filter(
                    ProviderBlacklist.provider_uid == provider_uid,
                    ProviderBlacklist.record_uid == record_uid,
                    ProviderBlacklist.base_table == 'agencies'
                )
                .one_or_none()
            )

            if not record:
                return None

            self.db.delete(record)
            self.db.commit()

            return {"deleted": True}

        except Exception as e:
            self.db.rollback()
            raise e
    
