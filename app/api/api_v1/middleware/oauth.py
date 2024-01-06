from fastapi import FastAPI, Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer

# We use this to extract the token from the request
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")

class OAuthMiddleware:
    def __init__(self):
        self = self

    async def __call__(self, token: str = Depends(oauth2_scheme)):
        authenticated = self.verify_token(token)
        if not authenticated:
            raise HTTPException(status_code=401, detail="Not authenticated")
        
        return authenticated
    
    def verify_token(self, token: str):
        # do something to verify the token
        return True