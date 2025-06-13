from typing import List

from sqlalchemy import func, case
from sqlalchemy.future import select
from sqlalchemy.inspection import inspect
from sqlalchemy.orm import Session, selectinload

from app.models.intermediary import Intermediary
from app.models.address import Address
from app.schemas.intermediary import IntermediaryDTO

from ..repository.intermediary_repository import IntermediaryRepository


class IntermediaryService:

    def __init__(self, db: Session, intermediary_repo: IntermediaryRepository, intermediary: IntermediaryDTO = None):
        # Initialize the service with database session
        self.intermediary = intermediary
        self.db = db
        self.intermediary_repo = intermediary_repo

    async def list(self, request) -> List[dict]:  # Adjust the return type as needed
        # Extract request parameters with defaults
        limit = request.limit if request.limit is not None else 1000
        offset = request.offset if request.offset is not None else 0
        count = request.count if request.count is not None else False
        name = request.name if request.name is not None else ""

        # Start building the query
        query = select(Intermediary).outerjoin(Address).options(selectinload(Intermediary.address))
        query = query.where(Intermediary.deleted_at.is_(None), Intermediary.approved == 1)
        
        query = query.order_by(
            case(
                (Intermediary.name == "Direct Appointment - No Wholesaler/GA", 0), 
                (Intermediary.name == "Not Found", 1),
                else_=2
            ),
            Intermediary.name 
        )

        # Filtering by name if a name is provided
        if name:
            query = query.where(Intermediary.name.like(f"%{name}%"))

        if count:
            # Execute the count query asynchronously
            total_count = await self.db.scalar(
                query.order_by(None).with_only_columns([func.count()])
            )
            return {"count": total_count}

        # Apply pagination
        query = query.offset(offset).limit(limit)

        # Execute the query and fetch results
        result = self.db.execute(query)
        intermediaries = result.scalars().all()

        # Convert each result to a dictionary
        def object_to_dict(obj):
            return {
                i.key: getattr(obj, i.key) for i in inspect(obj).mapper.column_attrs
            }

        # Map the results to a list of dictionaries, including address details
        response = []
        for intermediary in intermediaries:
            intermediary_dict = object_to_dict(intermediary)
            if intermediary.address:
                intermediary_dict["address"] = object_to_dict(intermediary.address)
            else:
                intermediary_dict["address"] = None
            response.append(intermediary_dict)
        return response

    async def update_intermediary_approval(self, intermediary_uid: str, approved: int) -> bool:
        """
        Approve or reject an intermediary by updating its approval status.

        This method delegates the update operation to the repository and returns
        whether the intermediary was successfully updated.

        Args:
            intermediary_uid (str): The unique identifier of the intermediary.
            approved (int): The approval status to be set (1 for approved, 0 for rejected).

        Returns:
            bool: True if the intermediary was found and updated, False otherwise.
        """
        Intermediary = self.intermediary_repo.update_approved(intermediary_uid, approved)
        return Intermediary is not None
    
    async def active_inactive_intermediaries(self, request) -> List[dict]:
        """
        Calls the repository layer to retrieve a list of active and inactive intermediaries.

        This service method delegates the request to the carrier repository and returns the result.
        It is typically used to abstract the business logic and serve as a bridge between the API
        route handler and the data access layer.

        Args:
            request: IntermediaryRequestDTO containing filter criteria such as limit, offset, name, and count.

        Returns:
            List[dict]: A list of intermediaries represented as dictionaries, including any relevant fields.
        """
        intermediaries = self.intermediary_repo.active_inactive_intermediaries(request)
        return intermediaries