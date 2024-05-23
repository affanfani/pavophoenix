from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import StreamingResponse
import json
import asyncio

from app.utils import db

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
        print("Request received")
        request_body = await request.body()
        
        # Check if there is content to read
        request_data = {
            "path": request.url.path,
            "method": request.method,
            "headers": dict(request.headers),
            "body": request_body.decode('utf-8') if request_body else None
        }

        async def receive():
            return {"type": "http.request", "body": request_body}

        print("Process request")
        # Process the request
        response = await call_next(Request(request.scope, receive))
        print("Request processed")
        print("Response received: ", response.status_code)
        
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
        
        response_data = {
            "status_code": response.status_code,
            "body": response_body,
            "headers": dict(response.headers)
        }

        if request.url.path not in ["/api/v1/heartbeat/", "/api/v1/heartbeat"]:
            # Log to the database (this function needs to be implemented)
            await log_to_database(request_data, response_data)

        print("Response logged to DB")
        
        # Create a new response to send back to the client
        return Response(content=response_body, status_code=response.status_code, headers=dict(response.headers))

async def log_to_database(request_data, response_data):
    request_json = json.dumps(request_data)
    response_json = json.dumps(response_data)
    path = request_data.get("path")
    status_code = response_data.get("status_code")
    method = request_data.get("method")

    # Implementation to save log to the database
    # Use an asynchronous database library like databases or asyncpg
    dbUtil = await db.DatabaseUtil.create()
    async with dbUtil.pool.connection() as connection:
        async with connection.cursor() as cursor:
            await cursor.execute(
                """
                INSERT INTO logging.requests
                (request_data, response_data, path, status_code, method)
                values (%(request_data)s, %(response_data)s, %(path)s, %(status_code)s, %(method)s);
                """,
                {"request_data":request_json, "response_data": response_json, "path": path, "status_code": status_code, "method": method},
            )
            await connection.commit()