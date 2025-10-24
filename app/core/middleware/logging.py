from fastapi import Request, Response, BackgroundTasks
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import StreamingResponse
from starlette.concurrency import run_in_threadpool

import json
import time
import re
import logging
from urllib.parse import unquote

from app.models import AuthorizationToken
from app.models import PartnerRequest

from app.db.database import session_scope_context
from app.utils.strings import generate_uid

logger = logging.getLogger(__name__)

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
    # Define patterns that indicate bot/scanner traffic
    BOT_PATTERNS = [
        r'\.php(\?.*)?$',  # PHP files (with optional query strings)
        r'\/(phpmyadmin|pma|mysql|mysqladmin|myadmin|dbadmin)',  # Database admin tools
        r'\/(wp-|wordpress)',  # WordPress paths
        r'\/\.(env|git|aws|htaccess|htpasswd|config)',  # Hidden/config files
        r'\/(admin|administrator|panel|cpanel|manager)(?!\/api)',  # Admin panels (except /admin/api)
        r'\/(robots\.txt|sitemap\.xml|favicon\.ico|apple-touch-icon)',  # Bot/browser files
        r'\/eval-stdin\.php',  # PHPUnit exploit
        r'\/(cgi-bin|scripts|aspnet_client)',  # Legacy script directories
        r'\.(asp|aspx|jsp|cgi)$',  # Non-Python web files
        r'\/shell\.',  # Shell backdoor attempts
        r'\/(backup|sql|dump|db)',  # Database dump attempts
    ]

    # User agents that indicate bots/scanners
    BOT_USER_AGENTS = [
        'scanner', 'scan', 'spider', 'crawl', 'bot',
        'slurp', 'scraper', 'wpscan', 'nikto', 'sqlmap',
        'dirbuster', 'nessus', 'openvas', 'acunetix'
    ]

    def should_skip_logging(self, request: Request, response: Response) -> bool:
        """Determine if this request should be skipped from logging"""
        path = request.url.path

        # Check for excessively long paths (potential attack)
        if len(path) > 2048:
            logger.warning(f"Skipping request with excessive path length: {len(path)}")
            return True

        # Decode URL-encoded paths to catch obfuscation attempts
        try:
            path_decoded = unquote(path)
        except Exception:
            # If decoding fails, use original path
            path_decoded = path

        # Check both original and decoded paths
        paths_to_check = [path]
        if path_decoded != path:
            paths_to_check.append(path_decoded)
            logger.warning(f"URL-encoded request detected: {path[:100]} -> {path_decoded[:100]}")

        # Always skip heartbeat and docs
        for check_path in paths_to_check:
            if check_path in ["/api/v1/heartbeat/", "/api/v1/heartbeat", "/docs"]:
                return True

        # Check for bot/scanner patterns in both encoded and decoded paths
        for check_path in paths_to_check:
            for pattern in self.BOT_PATTERNS:
                if re.search(pattern, check_path, re.IGNORECASE):
                    logger.warning(f"Skipping bot/scanner request: {check_path[:100]}")
                    return True

        # Skip 404s from non-authenticated, non-API paths
        if response.status_code == 404:
            # Check both original and decoded paths for API prefix
            is_api_path = any(p.startswith('/api/') for p in paths_to_check)
            if not is_api_path:
                auth_header = request.headers.get('authorization')
                if not auth_header:
                    logger.info(f"Skipping unauthenticated 404: {path[:100]}")
                    return True

        # Check for bot user agents
        user_agent = request.headers.get('user-agent', '').lower()
        for bot_pattern in self.BOT_USER_AGENTS:
            if bot_pattern in user_agent:
                logger.warning(f"Skipping bot user-agent: {user_agent[:100]} for path: {path[:100]}")
                return True

        return False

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

        # Check if we should skip logging this request
        if not self.should_skip_logging(request, response):
            save_request_to_database(request_data)
        else:
            # Log that we skipped it for monitoring
            logger.debug(f"Skipped logging: {request.method} {request.url.path} - Status: {response.status_code}")
            
        # Create a new response to send back to the client
        return Response(content=response_body, status_code=response.status_code, headers=dict(response.headers))

def save_request_to_database(request_data):

    

    request_json = json.dumps(request_data)

    request_uid = generate_uid("req")
    endpoint = request_data.get("endpoint")
    query_string = request_data.get("query_string")
    method = request_data.get("method")
    return_code = request_data.get("return_code")
    response_data = json.dumps(request_data.get("response_data"))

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