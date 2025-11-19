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
        logger.info(
            constants.LOGGER_INFO_ADMIN_UPDATE_QUOTE_SERVICE,
            extra={
                "request": request.model_dump(exclude_none=True, exclude_unset=True)
            }
        )
        return await self.provider_blacklist_repo.create_provider_blacklist(request)

        
    async def update_provider_blacklist_by_id(self, id: int, request: ProviderBlacklistRequestDTO):

        logger.info(
            constants.LOGGER_INFO_ADMIN_UPDATE_QUOTE_SERVICE,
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

        logger.info(
            constants.LOGGER_INFO_ADMIN_UPDATE_QUOTE_SERVICE,
            extra={
                "provider_uid": provider_uid,
                "record_uid": record_uid
            }
        )        
            
        provider_blacklist = await self.provider_blacklist_repo.delete_provider_blacklist_by_provider_uid(provider_uid, record_uid)
        
        if not provider_blacklist:
            raise ValueError(f"Provider with ID {provider_uid} and record with UID {record_uid} not found")

        return jsonable_encoder(provider_blacklist)
        
