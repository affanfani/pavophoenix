from datetime import datetime
from typing import Optional, List

import pytz
from sqlalchemy import update, select, func, case, text, bindparam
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
        if isinstance(request.policy_uids, str):
            policy_uids = [request.policy_uids]
        elif isinstance(request.policy_uids, list):
            policy_uids = request.policy_uids
        else:            
            policy_uids = []
            
        limit = request.limit if request.limit is not None else 1000
        offset = request.offset if request.offset is not None else 0
        count = request.count if request.count is not None else False
        name = request.name if request.name is not None else ""
        
        if not policy_uids:
            return []
        base_where = """
            WHERE (c.deleted_at IS NULL AND (c.approved = 1 OR (c.approved = 0 AND p.policy_uid IN :policy_uids AND p.deleted_at IS NULL)))
            """
        
        if name:
            base_where += " AND c.name LIKE :name"
        
        params = {
            "policy_uids": policy_uids,
            "limit": limit,
            "offset": offset,
        }    
        
        if name:
            params["name"] = f"%{name}%"
            
        if count:
            count_sql = f"""
            SELECT COUNT(DISTINCT c.carrier_uid) 
            FROM carriers c
            LEFT JOIN policies p ON TRIM(c.carrier_uid) = TRIM(p.carrier_uid)
            {base_where}
            """
            total_count_result = self.db.execute(
                text(count_sql).bindparams(bindparam("policy_uids", expanding=True)),
                params
            )
            total_count = total_count_result.scalar()
            return {"count": total_count}
        
        query_sql = f"""
            SELECT c.carrier_uid, c.name, c.approved, 
            GROUP_CONCAT(p.policy_uid) AS policies
            FROM carriers c
            LEFT JOIN policies p ON TRIM(c.carrier_uid) = TRIM(p.carrier_uid)
            {base_where} 
            GROUP BY c.carrier_uid, c.name, c.approved 
            ORDER BY
                CASE WHEN c.name = 'Not Found' THEN 1 ELSE 2 END,
                c.name                
            LIMIT :limit OFFSET :offset
            """

        result = self.db.execute(
            text(query_sql).bindparams(bindparam("policy_uids", expanding=True)),
            params
        )
        rows = result.fetchall()
        columns = result.keys()
        return [dict(zip(columns, row)) for row in rows]        