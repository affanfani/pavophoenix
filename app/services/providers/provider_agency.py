import ast
import asyncio
import random
import json

from datetime import datetime, timezone
from fastapi.encoders import jsonable_encoder
from sqlalchemy.orm import Session

from app.schemas.provider.provider_agency import ProviderAgencyCreateRequestDTO, ProviderAgencyRequestDTO

from app.repository.provider_agency_repository import ProviderAgencyRepository

from app.utils.constants import Constants
from app.utils.exceptions import BadRequestException, InternalException, NotFoundException
from app.constants import constants

from app.core.log import logger

class ProviderAgencyService:
    
    def __init__(self, db: Session):
        self.db = db
        self.provider_agency_repo = ProviderAgencyRepository(db)

    
    async def create_provider_agency(self, request: ProviderAgencyCreateRequestDTO):
        """
        Creates a new provider agency by sending the request to the repository.

        Logs the request details before calling the repository method to persist the data.

        Args:
            request (ProviderAgencyCreateRequestDTO): The data required to create the new provider agency.

        Returns:
            dict: The result of the creation operation, typically the created agency's details.
        """
        logger.info(
            constants.LOGGER_INFO_ADMIN_CREATE_PROVIDER_AGENCY_SERVICE,
            extra={
                "payload": request.model_dump(exclude_none=True, exclude_unset=True)
            }
        )
        return await self.provider_agency_repo.create_provider_agency(request)

        
    async def update_provider_agency_by_id(self, id: int, request: ProviderAgencyRequestDTO):
        """
        Updates an existing provider agency based on its ID.

        Logs the update request details, attempts to update the provider agency, 
        and returns the updated agency details. If the agency with the given ID is not found, raises a ValueError.

        Args:
            id (int): The ID of the provider agency to be updated.
            request (ProviderAgencyRequestDTO): The data required to update the provider agency.

        Returns:
            dict: The updated provider agency details.

        Raises:
            ValueError: If no provider agency with the specified ID is found.
        """
        logger.info(
            constants.LOGGER_INFO_ADMIN_UPDATE_PROVIDER_AGENCY_SERVICE,
            extra={
                "id": id,
                "payload": request.model_dump(exclude_none=True, exclude_unset=True)
            }
        )        
            
        provider_agency = await self.provider_agency_repo.update_provider_agency_by_id(id, request)
        
        if not provider_agency:
            raise ValueError(f"Provider agency with ID {id} not found")

        return jsonable_encoder(provider_agency)
        
