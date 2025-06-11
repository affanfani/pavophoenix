from datetime import datetime
from typing import Optional, List

import pytz
from sqlalchemy import update, select, func, case
from sqlalchemy.orm import Session, selectinload
from sqlalchemy.inspection import inspect

from ..models.carrier import Carrier
from app.models.address import Address


class CarrierRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_by_id(self, carrier_uid: str) -> Carrier:
        return self.db.query(Carrier).filter(Carrier.carrier_uid == carrier_uid).first()

    def update_approved(self, carrier_uid: str, approved: int) -> Optional[Carrier]:
        """
        Update the approval status of an carrier in the database.

        This method updates the `approved` field for the carrier with the given UID
        and returns the updated carrier instance.

        Args:
            carrier_uid (str): The unique identifier of the carrier.
            approved (int): The new approval status (typically 0 or 1).

        Returns:
            Optional[Carrier]: The updated carrier object if found, otherwise None.
        """
        stmt = (
            update(Carrier)
            .where(Carrier.carrier_uid == carrier_uid)
            .values(
                approved=approved,
                updated_at=datetime.utcnow()
            )
        )
        self.db.execute(stmt)
        self.db.commit()
        
        updated_carrier = self.db.get(Carrier, carrier_uid)
        return updated_carrier
    
    def active_inactive_carriers(self, request) -> List[dict]:
        """
        Retrieves a list of active or inactive carriers from the database, with optional filters and pagination.

        This method builds and executes a SQLAlchemy query to fetch carriers based on the provided parameters.
        It also supports filtering by name, counting total results, and loading related address information.

        Args:
            request: CarrierRequestDTO containing filter and pagination parameters:
                - limit (int): Maximum number of records to return.
                - offset (int): Number of records to skip.
                - count (bool): If True, return only the count of matching records.
                - name (str): Optional name filter for carrier names.

        Returns:
            List[dict] or dict: A list of carrier dictionaries (with nested address info if available),
            or a dictionary with a "count" key if the count flag is set.
        """        
        limit = request.limit if request.limit is not None else 1000
        offset = request.offset if request.offset is not None else 0
        count = request.count if request.count is not None else False
        name = request.name if request.name is not None else ""

        # Start building the query
        query = select(Carrier).outerjoin(Address).options(selectinload(Carrier.address))
        query = query.where(Carrier.deleted_at.is_(None))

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
            total_count = self.db.scalar(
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

        # Map the results to a list of dictionaries, including address details
        response = []
        for carrier in carriers:
            carrier_dict = object_to_dict(carrier)
            if carrier.address:
                carrier_dict["address"] = object_to_dict(carrier.address)
            else:
                carrier_dict["address"] = None
            response.append(carrier_dict)
        return response