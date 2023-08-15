import jwt
from pydantic import BaseModel
from fastapi import HTTPException
from starlette.status import HTTP_401_UNAUTHORIZED
import os


# TODO this is a base but needs adapting with the payloads we will actually be carrying.
class JWTMeta(BaseModel):
    iss: str
    sub: str
    aud: str
    exp: int


class JWTUser(BaseModel):
    username: str
    email: str
    roles: list[str]


class JWT(BaseModel):
    meta: JWTMeta
    user: JWTUser


def decode_jwt(token: str) -> JWT:
    """
    Decode the JWT token and verify its signature.
    """
    PUBLIC_KEY = os.environ.get("RSA_PUBLIC_KEY")

    if not PUBLIC_KEY:
        raise HTTPException(
            status_code=HTTP_401_UNAUTHORIZED,
            detail="Server misconfigured. RSA_PUBLIC_KEY missing.",
        )

    try:
        # Decode JWT token and verify with the RSA public key
        payload = jwt.decode(token, PUBLIC_KEY, algorithms=["RS256"])

        meta = JWTMeta(
            iss=payload.get("iss"),
            sub=payload.get("sub"),
            aud=payload.get("aud"),
            exp=payload.get("exp"),
        )

        user = JWTUser(
            username=payload.get("username"),
            email=payload.get("email"),
            roles=payload.get("roles", []),
        )

        return JWT(meta=meta, user=user)

    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=HTTP_401_UNAUTHORIZED, detail="Token has expired"
        )
    except jwt.JWTError:
        raise HTTPException(
            status_code=HTTP_401_UNAUTHORIZED, detail="Token is invalid"
        )
