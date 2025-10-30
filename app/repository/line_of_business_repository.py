from datetime import datetime
from typing import Optional, List

import pytz
from sqlalchemy import update, select, func, case, text, bindparam
from sqlalchemy.orm import Session, selectinload
from sqlalchemy.inspection import inspect
from app.models.line_of_business import LineOfBusiness

class LineOfBusinessRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_names_by_uid(self, list_lob_uid: List[str])-> List[LineOfBusiness]:
        lob_data = (
            self.db.query(LineOfBusiness)
            .filter(
                LineOfBusiness.line_of_business_uid.in_(list_lob_uid),
                LineOfBusiness.deleted_at.is_(None)
            )
            .all()
        )    
        
        return lob_data