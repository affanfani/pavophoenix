from fastapi import APIRouter, Depends

from app.api.api_v1.middleware.jwt import JWT, get_jwt_token

router = APIRouter()


@router.get("/")
async def say_hello(jwt: JWT = Depends(get_jwt_token)):
    return {"message": "Hello from Pavo!"}
