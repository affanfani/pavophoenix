from app.models.carrier import Carrier
from app.schemas.carrier import CarriersDTO
from sqlalchemy.orm import Session
from sqlalchemy.inspection import inspect
from sqlalchemy.future import select
from typing import List
from sqlalchemy import func, case


class CarriersService:

    def __init__(self, db: Session, carriers: CarriersDTO = None):
        # Initialize the service with database session
        self.carriers = carriers
        self.db = db

    async def list(self, request) -> List[dict]:
        # Extract request parameters with defaults
        limit = request.limit if request.limit is not None else 1000
        offset = request.offset if request.offset is not None else 0
        count = request.count if request.count is not None else False
        name = request.name if request.name is not None else ""

        # Start building the query
        query = select(Carrier)
        query = query.order_by(
            case(
                (Carrier.name == "Not Found", 1),
                else_=2
            ),
            Carrier.name 
        )

        # Filtering by name if a name is provided
        if name:
            query = query.where(Carrier.name.like(f"%{name}%"))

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
        carriers = result.scalars().all()

        # Convert each result to a dictionary
        def object_to_dict(obj):
            return {
                c.key: getattr(obj, c.key) for c in inspect(obj).mapper.column_attrs
            }

        # Map the results to a list of dictionaries
        return [object_to_dict(carrier) for carrier in carriers]
