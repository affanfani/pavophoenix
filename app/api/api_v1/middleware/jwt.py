import jwt
from pydantic import BaseModel
from fastapi import HTTPException, Request
import os


# TODO this is a base but needs adapting with the payloads we will actually be carrying.
class JWTMeta(BaseModel):
    iat: int
    exp: int


class JWTUser(BaseModel):
    username: str
    email: str
    roles: list[str]


class JWT(BaseModel):
    meta: JWTMeta
    provider_short_name: str
    appId: str


def decode_jwt(token: str) -> JWT:
    """
    Decode the JWT token and verify its signature.
    """
    PUBLIC_KEY = os.environ.get("EXAMPLE_PARTNER_RSA_KEY")

    if not PUBLIC_KEY:
        raise HTTPException(
            status_code=401,
            detail="Server misconfigured. RSA_PUBLIC_KEY missing.",
        )

    try:
        # Decode JWT token and verify with the RSA public key
        payload = jwt.decode(token, PUBLIC_KEY, algorithms=["RS256"])

        meta = JWTMeta(
            iat=payload.get("iat"),
            exp=payload.get("exp"),
        )

        return JWT(meta=meta, **payload)

    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token has expired")
    except jwt.PyJWTError:
        # Print some description of the error

        print("PyJWTError", jwt.PyJWTError)

        raise HTTPException(status_code=401, detail="Token is invalid")


def get_jwt_token(request: Request) -> JWT:
    auth_token = request.headers.get("Authorization")

    if not auth_token or "bearer" not in auth_token.lower():
        raise HTTPException(
            status_code=401,
            detail="Bearer token missing or malformed.",
        )

    token = auth_token.split(" ")[1]
    return decode_jwt(token)
