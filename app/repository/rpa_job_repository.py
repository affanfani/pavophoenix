import os
import ast
from datetime import datetime, timezone, timedelta
from typing import Optional
from urllib.parse import urlparse, unquote

from sqlalchemy import case
from sqlalchemy.orm import Session

from ..models.application.application import Application
from app.models.application.quote import Quote
    
from app.utils.constants import Constants
from app.core.log import logger


class RpaJobRepository:
    def __init__(self, db: Session):
        self.db = db
                
    
    def get_active_firstlink_applications(self):
        """
        Retrieves all active FirstLink applications with an AccountNumber in the external identifiers.

        This method performs a query to the database to fetch applications associated with the FirstLink provider
        that have an "accepted" quote status. It filters for applications that are not marked as deleted and ensures
        that the external identifiers of the associated quote contain an "AccountNumber". 

        The results are returned as a list of application IDs and their corresponding external identifiers.

        Args:
            None

        Returns:
            list: A list of tuples containing application IDs and their external identifiers.
        """
        firstlink_applications = (
            self.db.query(
                Application.id.label("application_id"),
                Quote.external_identifiers
            )
            .join(Quote, Quote.application_id == Application.id)
            .filter(Application.deleted_at.is_(None))
            .filter(Quote.provider_uid == Constants.PROVIDER_FIRSTLINK)
            .filter(Quote.status == "accepted")
            .filter(
                case(
                    [
                        (Quote.external_identifiers.like('%"AccountNumber"%'), True)
                    ],
                    else_=False
                )
            )
            .all()
        )

        return firstlink_applications    
        
    