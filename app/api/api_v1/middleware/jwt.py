from typing import List, Optional
import jwt
from pydantic import BaseModel
from fastapi import Depends, HTTPException, Request
import os


# TODO this is a base but needs adapting with the payloads we will actually be carrying.
class JWTMeta(BaseModel):
    iat: int
    exp: int


class JWTUser(BaseModel):
    username: str
    email: str
    roles: list[str]


# Possible scopes
class Scopes:
    # Read
    READ = "read"
    # Write
    WRITE = "write"
    # Admin
    ADMIN = "admin"


class JWT(BaseModel):
    iss: str  # issuer a URL or URN to uniquely identify the issuer of the token TODO add example.
    aud: str  # audience in this case should always be pavo
    exp: int  # expiry time
    nbf: int  # not before time
    iat: int  # issued at time
    scope: str  # scope of the token
    # Might not be used for now as we dont have a way of persisting this.
    # jti: str  # unique identifier for the token
    # https://pavoinsure.com/partnerAgencyID is the partner agency ID
    partnerAgencyID: Optional[str]
    insuredEmail: Optional[str]
    applicationUID: Optional[str]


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
        payload = jwt.decode(token, PUBLIC_KEY, algorithms=["RS256"], audience="pavo")

        return JWT(
            iss=payload["iss"],
            aud=payload["aud"],
            exp=payload["exp"],
            nbf=payload["nbf"],
            iat=payload["iat"],
            scope=payload["scope"],
            partnerAgencyID=payload.get("https://pavoinsure.com/partnerAgencyID"),
            insuredEmail=payload.get("https://pavoinsure.com/insuredEmail"),
            applicationUID=payload.get("https://pavoinsure.com/applicationUID"),
        )

    except jwt.ExpiredSignatureError as e:
        print("Details: ", e)
        raise HTTPException(status_code=401, detail="Token has expired")
    except jwt.PyJWTError as e:
        # Print some description of the error

        print("Details: ", e)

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


# Layers on top of the get_jwt_token function to provide access control
def assert_access_conditions(required_scopes: List[str], require_uids: bool = False):
    def inner(jwt: JWT = Depends(get_jwt_token)):
        # Validate the scopes
        if jwt.scope not in required_scopes:
            raise HTTPException(status_code=403, detail="Permission Denied")

        # Validate application and agency UID if required
        if require_uids and not (jwt.applicationUID and jwt.partnerAgencyID):
            raise HTTPException(status_code=400, detail="UIDs are required")

        return jwt

    return inner
