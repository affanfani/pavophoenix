from datetime import datetime
from typing import Optional, List

import pytz
from sqlalchemy import update, select, func, case, text, bindparam
from sqlalchemy.orm import Session, selectinload
from sqlalchemy.inspection import inspect

from ..models.intermediary import Intermediary
from app.models.address import Address
from app.queries.intermediary_queries import active_inactive_base_where, get_count_sql, get_query_sql


class IntermediaryRepository:
    def __init__(self, db: Session):
        self.db = db  

    def update_approved(self, intermediary_uid: str, approved: int) -> Optional[Intermediary]:
        """
        Update the approval status of an intermediary in the database.

        This method updates the `approved` field for the intermediary with the given UID
        and returns the updated intermediary instance.

        Args:
            intermediary_uid (str): The unique identifier of the intermediary.
            approved (int): The new approval status (typically 0 or 1).

        Returns:
            Optional[Intermediary]: The updated intermediary object if found, otherwise None.
        """
        stmt = (
            update(Intermediary)
            .where(Intermediary.intermediary_uid == intermediary_uid)
            .values(
                approved=approved,
                updated_at=datetime.utcnow()
            )
        )
        self.db.execute(stmt)
        self.db.commit()
        
        updated_intermediary = self.db.get(Intermediary, intermediary_uid)
        return updated_intermediary

    def active_inactive_intermediaries(self, request) -> List[dict]:
        """
        Retrieves a list of active or inactive intermediaries from the database, with optional filters and pagination.

        This method builds and executes a SQLAlchemy query to fetch intermediaries based on the provided parameters.
        It also supports filtering by name, counting total results, and loading related address information.

        Args:
            request: IntermediaryRequestDTO containing filter and pagination parameters:
                - limit (int): Maximum number of records to return.
                - offset (int): Number of records to skip.
                - count (bool): If True, return only the count of matching records.
                - name (str): Optional name filter for intermediary names.

        Returns:
            List[dict] or dict: A list of intermediary dictionaries (with nested address info if available),
            or a dictionary with a "count" key if the count flag is set.
        """ 
        if isinstance(request.policy_uids, str):
            policy_uids = [request.policy_uids]
        elif isinstance(request.policy_uids, list):
            policy_uids = request.policy_uids
        else:            
            return []
                   
        limit = request.limit if request.limit is not None else 1000
        offset = request.offset if request.offset is not None else 0
        count = request.count if request.count is not None else False
        name = request.name if request.name is not None else ""
        
        base_where = active_inactive_base_where
        
        if name:
            base_where += " AND i.name LIKE :name"
            
        params = {
            "policy_uids": policy_uids,
            "limit": limit,
            "offset": offset,
        }    
        
        if name:
            params["name"] = f"%{name}%"
            
        if count:
            count_sql = get_count_sql().format(base_where=base_where)
            total_count_result = self.db.execute(
                text(count_sql).bindparams(bindparam("policy_uids", expanding=True)),
                params
            )
            total_count = total_count_result.scalar()
            return {"count": total_count}
        
        query_sql = get_query_sql().format(base_where=base_where)
        result = self.db.execute(
            text(query_sql).bindparams(bindparam("policy_uids", expanding=True)),
            params
        )
        rows = result.fetchall()
        columns = result.keys()
        return [dict(zip(columns, row)) for row in rows]   

    def get_names_by_uid(self, list_intermediary_uid: List[str])-> List[Intermediary]:
        intermediary_data = (
            self.db.query(Intermediary)
            .filter(
                Intermediary.intermediary_uid.in_(list_intermediary_uid),
                Intermediary.deleted_at.is_(None)
            )
            .all()
        )    
        
        return intermediary_data