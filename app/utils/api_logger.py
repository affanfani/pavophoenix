import json
import time
from datetime import datetime
from typing import Optional, Dict, Any

from sqlalchemy.orm import Session

from app.db.database import session_scope_context
from app.models.api_log import APILog
from app.utils.strings import generate_uid


class APILogger:
    """
    Class for logging calls to external APIs.
    This class provides methods for logging API requests and responses.
    """

    def __init__(self, db: Optional[Session] = None):
        """
        Initialize the logger with an optional database session.
        If a session is not provided, a new one will be created when needed.
        """
        self.db = db
        self._start_time = None
        self._log_uid = None

    def start_request(
        self,
        api_name: str,
        endpoint: str,
        method: str,
        request_data: Any = None,
        headers: Dict = None,
    ) -> str:
        """
        Log the start of a request to an external API.

        Args:
            api_name: Name of the API (e.g., "FinancePro", "PBS", etc.)
            endpoint: URL of the API endpoint
            method: HTTP method used (GET, POST, etc.)
            request_data: Request data (optional)
            headers: Request headers (optional)

        Returns:
            str: The UID of the created record
        """
        self._start_time = time.time()
        self._log_uid = generate_uid("apilog")

        # Convert request_data to text format if necessary
        request_text = None
        if request_data is not None:
            if isinstance(request_data, dict) or isinstance(request_data, list):
                try:
                    request_text = json.dumps(request_data)
                except:
                    request_text = str(request_data)
            elif isinstance(request_data, str):
                request_text = request_data
            else:
                request_text = str(request_data)

        # Convert headers to text format
        headers_text = None
        if headers is not None:
            try:
                headers_text = json.dumps(headers)
            except:
                headers_text = str(headers)

        # Create initial record in the database
        with session_scope_context() if self.db is None else self.db as session:
            log_entry = APILog(
                log_uid=self._log_uid,
                api_name=api_name,
                endpoint=endpoint,
                method=method,
                request_data=request_text,
                request_headers=headers_text,
                request_time=datetime.now(),
            )
            session.add(log_entry)
            session.commit()

        return self._log_uid

    def complete_request(
        self,
        log_uid: str,
        status_code: int,
        response_data: Any = None,
        error: str = None,
    ):
        """
        Update an existing record with response information.

        Args:
            log_uid: UID of the record to update
            status_code: HTTP status code of the response
            response_data: Response data (optional)
            error: Runtime error (optional)
        """
        # Calculate execution time if started with start_request
        execution_time = None
        if self._start_time is not None and self._log_uid == log_uid:
            execution_time = time.time() - self._start_time
            self._start_time = None
            self._log_uid = None

        # Convert response_data to text format if necessary
        response_text = None
        if response_data is not None:
            if isinstance(response_data, dict) or isinstance(response_data, list):
                try:
                    response_text = json.dumps(response_data)
                except:
                    response_text = str(response_data)
            elif isinstance(response_data, str):
                response_text = response_data
            else:
                response_text = str(response_data)

        # Update record in the database
        with session_scope_context() if self.db is None else self.db as session:
            log_entry = session.query(APILog).filter(APILog.log_uid == log_uid).first()
            if log_entry:
                log_entry.status_code = status_code
                log_entry.response_data = response_text
                log_entry.runtime_error = error
                log_entry.execution_time = execution_time
                log_entry.response_time = datetime.now()
                log_entry.updated_at = datetime.now()
                session.commit()

    async def log_request(
        self,
        api_name: str,
        endpoint: str,
        method: str,
        request_data: Any = None,
        headers: Dict = None,
        status_code: int = None,
        response_data: Any = None,
        error: str = None,
    ) -> str:
        """
        Log a complete request in a single call.
        Useful for logging requests after they occur.

        Args:
            api_name: Name of the API
            endpoint: URL of the API endpoint
            method: HTTP method used
            request_data: Request data (optional)
            headers: Request headers (optional)
            status_code: HTTP status code of the response (optional)
            response_data: Response data (optional)
            error: Runtime error (optional)

        Returns:
            str: The UID of the created record
        """
        log_uid = generate_uid("apilog")

        # Convert request_data to text format if necessary
        request_text = None
        if request_data is not None:
            if isinstance(request_data, dict) or isinstance(request_data, list):
                try:
                    request_text = json.dumps(request_data)
                except:
                    request_text = str(request_data)
            elif isinstance(request_data, str):
                request_text = request_data
            else:
                request_text = str(request_data)

        # Convert headers to text format
        headers_text = None
        if headers is not None:
            try:
                headers_text = json.dumps(headers)
            except:
                headers_text = str(headers)

        # Convert response_data to text format if necessary
        response_text = None
        if response_data is not None:
            if isinstance(response_data, dict) or isinstance(response_data, list):
                try:
                    response_text = json.dumps(response_data)
                except:
                    response_text = str(response_data)
            elif isinstance(response_data, str):
                response_text = response_data
            else:
                response_text = str(response_data)

        # Create record in the database
        with session_scope_context() if self.db is None else self.db as session:
            log_entry = APILog(
                log_uid=log_uid,
                api_name=api_name,
                endpoint=endpoint,
                method=method,
                request_data=request_text,
                request_headers=headers_text,
                request_time=datetime.now(),
                status_code=status_code,
                response_data=response_text,
                runtime_error=error,
                response_time=datetime.now() if status_code is not None else None,
            )
            session.add(log_entry)
            session.commit()

        return log_uid


# Create a global instance to use throughout the application
api_logger = APILogger()
