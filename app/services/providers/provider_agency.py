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
        logger.info(
            constants.LOGGER_INFO_ADMIN_UPDATE_QUOTE_SERVICE,
            extra={
                "request": request.model_dump(exclude_none=True, exclude_unset=True)
            }
        )
        return await self.provider_agency_repo.create_provider_agency(request)

        
    async def update_provider_agency_by_uids(self, id: int, request: ProviderAgencyRequestDTO):

        logger.info(
            constants.LOGGER_INFO_ADMIN_UPDATE_QUOTE_SERVICE,
            extra={
                "id": id,
                "request": request.model_dump(exclude_none=True, exclude_unset=True)
            }
        )        
            
        provider_agency = await self.provider_agency_repo.update_provider_agency_by_uids(id, request)
        
        if not provider_agency:
            raise ValueError(f"Provider agency with ID {id} not found")

        return jsonable_encoder(provider_agency)
        
