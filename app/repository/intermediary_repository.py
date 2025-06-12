from datetime import datetime
from typing import Optional, List

import pytz
from sqlalchemy import update, select, func, case, text, bindparam
from sqlalchemy.orm import Session, selectinload
from sqlalchemy.inspection import inspect

from ..models.intermediary import Intermediary
from app.models.address import Address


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
            policy_uids = []
                   
        limit = request.limit if request.limit is not None else 1000
        offset = request.offset if request.offset is not None else 0
        count = request.count if request.count is not None else False
        name = request.name if request.name is not None else ""

        if not policy_uids:
            return []
        base_where = """
            WHERE (i.deleted_at IS NULL AND (i.approved = 1 OR (i.approved = 0 AND pi.policy_uid IN :policy_uids AND pi.deleted_at IS NULL)))
            """
        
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
            count_sql = f"""
            SELECT COUNT(DISTINCT i.intermediary_uid) 
            FROM intermediaries i
            LEFT JOIN policy_intermediaries pi ON TRIM(i.intermediary_uid) = TRIM(pi.intermediary_uid)
            {base_where}
            """
            total_count_result = self.db.execute(
                text(count_sql).bindparams(bindparam("policy_uids", expanding=True)),
                params
            )
            total_count = total_count_result.scalar()
            return {"count": total_count}
        
        query_sql = f"""
            SELECT i.intermediary_uid, i.name, i.approved, 
            GROUP_CONCAT(pi.policy_uid) AS policies
            FROM intermediaries i
            LEFT JOIN policy_intermediaries pi ON TRIM(i.intermediary_uid) = TRIM(pi.intermediary_uid)
            {base_where} 
            GROUP BY i.intermediary_uid, i.name, i.approved 
            ORDER BY
                CASE 
                    WHEN i.name = 'Direct Appointment - No Wholesaler/GA' THEN 0 
                    WHEN i.name = 'Not Found' THEN 1 
                    ELSE 2
                END,
                i.name                
            LIMIT :limit OFFSET :offset
            """

        result = self.db.execute(
            text(query_sql).bindparams(bindparam("policy_uids", expanding=True)),
            params
        )
        rows = result.fetchall()
        columns = result.keys()
        return [dict(zip(columns, row)) for row in rows]    
            
        # Start building the query
        #query = select(Intermediary).outerjoin(Address).options(selectinload(Intermediary.address))
        #query = query.where(Intermediary.deleted_at.is_(None))
        #
        #query = query.order_by(
        #    case(
        #        (Intermediary.name == "Direct Appointment - No Wholesaler/GA", 0), 
        #        (Intermediary.name == "Not Found", 1),
        #        else_=2
        #    ),
        #    Intermediary.name 
        #)
#
        ## Filtering by name if a name is provided
        #if name:
        #    query = query.where(Intermediary.name.like(f"%{name}%"))
#
        #if count:
        #    # Execute the count query asynchronously
        #    total_count = self.db.scalar(
        #        query.order_by(None).with_only_columns([func.count()])
        #    )
        #    return {"count": total_count}
#
        ## Apply pagination
        #query = query.offset(offset).limit(limit)
#
        ## Execute the query and fetch results
        #result = self.db.execute(query)
        #intermediaries = result.scalars().all()
#
        ## Convert each result to a dictionary
        #def object_to_dict(obj):
        #    return {
        #        i.key: getattr(obj, i.key) for i in inspect(obj).mapper.column_attrs
        #    }
#
        ## Map the results to a list of dictionaries, including address details
        #response = []
        #for intermediary in intermediaries:
        #    intermediary_dict = object_to_dict(intermediary)
        #    if intermediary.address:
        #        intermediary_dict["address"] = object_to_dict(intermediary.address)
        #    else:
        #        intermediary_dict["address"] = None
        #    response.append(intermediary_dict)
        #return response
        #