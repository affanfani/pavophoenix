from datetime import datetime, timezone
from fastapi.encoders import jsonable_encoder
from sqlalchemy.orm import Session

from app.schemas.provider.provider_blacklist import ProviderBlacklistCreateRequestDTO, ProviderBlacklistRequestDTO
from app.repository.provider_blacklist_repository import ProviderBlacklistRepository
from app.utils.constants import Constants
from app.utils.exceptions import BadRequestException, InternalException, NotFoundException
from app.constants import constants

from app.core.log import logger

class ProviderBlacklistService:
    
    def __init__(self, db: Session):
        self.db = db
        self.provider_blacklist_repo = ProviderBlacklistRepository(db)

    
    async def create_provider_blacklist(self, request: ProviderBlacklistCreateRequestDTO):
        """
        Creates a new provider-blacklist record based on the provided request data.

        Logs the request details and attempts to create the provider-blacklist record in the repository.
        Returns the created provider-blacklist record details.

        Args:
            request (ProviderBlacklistCreateRequestDTO): The data to create a new provider-blacklist record.

        Returns:
            dict: The details of the newly created provider-blacklist record.

        Raises:
            Exception: If an unexpected error occurs while creating the provider-blacklist.
        """
        logger.info(
            constants.LOGGER_INFO_ADMIN_CREATE_PROVIDER_BLACKLIST_SERVICE,
            extra={
                "payload": request.model_dump(exclude_none=True, exclude_unset=True)
            }
        )
        return await self.provider_blacklist_repo.create_provider_blacklist(request)

        
    async def update_provider_blacklist_by_id(self, id: int, request: ProviderBlacklistRequestDTO):
        """
        Updates an existing provider-blacklist record by its ID with the provided data.

        Logs the request details and attempts to update the provider-blacklist record in the repository.
        If the record is found and updated, it returns the updated details.
        If no record is found with the provided ID, raises a `ValueError`.

        Args:
            id (int): The unique identifier of the provider-blacklist record to update.
            request (ProviderBlacklistRequestDTO): The data to update the existing provider-blacklist record.

        Returns:
            dict: The updated details of the provider-blacklist record.

        Raises:
            ValueError: If no provider-blacklist record is found with the provided ID.
            Exception: If an unexpected error occurs while updating the provider-blacklist.
        """
        logger.info(
            constants.LOGGER_INFO_ADMIN_UPDATE_PROVIDER_BLACKLIST_SERVICE,
            extra={
                "id": id,
                "request": request.model_dump(exclude_none=True, exclude_unset=True)
            }
        )        
            
        provider_blacklist = await self.provider_blacklist_repo.update_provider_blacklist_by_id(id, request)
        
        if not provider_blacklist:
            raise ValueError(f"Provider agency with ID {id} not found")

        return jsonable_encoder(provider_blacklist)
    
    
    async def delete_provider_blacklist_by_provider_uid(self, provider_uid: str, record_uid: str):
        """
        Deletes a provider-blacklist record based on the provided `provider_uid` and `record_uid`.

        Logs the deletion request details and attempts to delete the corresponding provider-blacklist record
        from the repository. If the record is found and deleted, it returns the deleted record's details.
        If no matching record is found, raises a `ValueError`.

        Args:
            provider_uid (str): The unique identifier of the provider whose blacklist record is to be deleted.
            record_uid (str): The unique identifier of the record to be deleted.

        Returns:
            dict: The details of the provider-blacklist record that was deleted.

        Raises:
            ValueError: If no provider-blacklist record is found matching the provided `provider_uid` and `record_uid`.
            Exception: If an unexpected error occurs while deleting the provider-blacklist record.
        """
        logger.info(
            constants.LOGGER_INFO_ADMIN_DELETE_PROVIDER_BLACKLIST_SERVICE,
            extra={
                "provider_uid": provider_uid,
                "record_uid": record_uid
            }
        )        
            
        provider_blacklist = await self.provider_blacklist_repo.delete_provider_blacklist_by_provider_uid(provider_uid, record_uid)
        
        if not provider_blacklist:
            raise ValueError(f"Provider with ID {provider_uid} and record with UID {record_uid} not found")

        return jsonable_encoder(provider_blacklist)
        
