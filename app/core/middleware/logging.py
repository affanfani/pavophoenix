from fastapi import Request, Response, BackgroundTasks
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import StreamingResponse
from starlette.concurrency import run_in_threadpool

import json
import time

from app.models import AuthorizationToken
from app.models import PartnerRequest

from app.db.database import session_scope_context
from app.utils.strings import generate_uid

class CloneableRequest(Request):
    def __init__(self, request: Request):
        self._request = request
        self._body = None

    async def body(self):
        if self._body is None:
            self._body = await self._request.body()
        return self._body

    def __getattr__(self, name):
        return getattr(self._request, name)

class DBLoggerMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        # Initialize an empty request body
        request_body = await request.body()
        request_headers = dict(request.headers)
        
        async def receive():
            return {"type": "http.request", "body": request_body}

        # Process the request
        response = await call_next(Request(request.scope, receive))
        
        # Ensure the response can be read
        body = b""
        if isinstance(response, StreamingResponse):
            response_body = [chunk async for chunk in response.body_iterator]
            body = b"".join(response_body)
            response = StreamingResponse(iter(response_body), status_code=response.status_code, headers=dict(response.headers))
        else:
            body = response.body
            response_body = body

        response_body = body.decode('utf-8') if body else None

        # Safely parse JSON from the response body or use raw text if parsing fails
        try:
            response_content = json.loads(response_body) if response_body and response_body.strip() else {}
        except json.JSONDecodeError:
            response_content = response_body

        request_data = {
            "headers": request_headers,
            "endpoint": request.url.path,
            "query_string": request.url.query,
            "method": request.method,
            "headers": dict(request.headers),
            "request_data": request_body.decode('utf-8') if request_body else None,
            "return_code": response.status_code,
            "response_data": response_body,
        }

        if request.url.path not in ["/api/v1/heartbeat/", "/api/v1/heartbeat", "/docs"]:
            save_request_to_database(request_data)
            
        # Create a new response to send back to the client
        return Response(content=response_body, status_code=response.status_code, headers=dict(response.headers))

def save_request_to_database(request_data):

    MAX_TEXT_SIZE = 65535  # MySQL TEXT column size limit

    def truncate_text(text):
        if text is None:
            return None
        # Convert text to bytes and truncate if it exceeds the size limit
        text_bytes = text.encode("utf-8")
        if len(text_bytes) > MAX_TEXT_SIZE:
            truncated_text = text_bytes[:MAX_TEXT_SIZE].decode("utf-8", errors="ignore")
            return truncated_text
        return text


    request_json = json.dumps(request_data)
    request_json = truncate_text(request_json)


    request_uid = generate_uid("req")
    endpoint = request_data.get("endpoint")
    query_string = request_data.get("query_string")
    method = request_data.get("method")
    return_code = request_data.get("return_code")
    # Convert response_data to JSON and truncate if necessary
    response_data = json.dumps(request_data.get("response_data"))
    response_data = truncate_text(response_data)

    # Get the partner_uid linked to the bearer token in the request headers
    auth_headers = request_data.get("headers", {}).get("authorization")
    token = auth_headers.split(" ")[1] if auth_headers else None
    
    with session_scope_context() as db_session:    
        result = db_session.query(AuthorizationToken).filter(AuthorizationToken.token == token).first()
        partner_uid = result.partner_uid if result else None
        
        if not partner_uid:
            partner_uid = None
        else:
            partner_uid = partner_uid

        log_request = PartnerRequest(
            request_uid=request_uid,
            partner_uid=partner_uid,
            endpoint=endpoint,
            method=method,
            query_string=query_string,
            request_data=request_json,
            return_code=return_code,
            response_data=response_data
        )
        db_session.add(log_request)
        db_session.commit()
        request_uid = log_request.partner_uid