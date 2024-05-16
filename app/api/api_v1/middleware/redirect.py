from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import RedirectResponse

class TrailingSlashMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        
        full_url = str(request.url)
        print("TrailingSlashMiddleware")
        print(f"Full URL: {full_url}")

        url = request.url.path
        print(f"URL Path: {url}")

        if not url.endswith('/') and not url.split('/')[-1].startswith('.'):
            new_url = f"{url}/"
            print(f"Redirecting to: {new_url}")

            return RedirectResponse(url=new_url)
        
        response = await call_next(request)
        
        return response

