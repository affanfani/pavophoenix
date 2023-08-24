from typing import List, Optional
import jwt
from pydantic import BaseModel
from fastapi import Depends, HTTPException, Request
import os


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
    # Decode the JWT without verification to get the issuer
    unverified_payload = jwt.decode(token, options={"verify_signature": False})
    issuer = unverified_payload.get("iss")

    # Define a mapping or logic to get the environment variable based on the issuer
    env_var_name = f"{issuer.upper()}_PARTNER_RSA_KEY"
    PUBLIC_KEY = os.environ.get(env_var_name)

    if not PUBLIC_KEY:
        raise HTTPException(
            status_code=401,
            detail=f"Server misconfigured. {env_var_name} missing.",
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
        # Split the JWT scopes into a list
        jwt_scopes = jwt.scope.split(" ")

        # Check that all required scopes are present in the JWT
        if not all(scope in jwt_scopes for scope in required_scopes):
            raise HTTPException(status_code=403, detail="Permission Denied")

        # Validate application and agency UID if required
        if require_uids and not (jwt.applicationUID and jwt.partnerAgencyID):
            raise HTTPException(status_code=400, detail="UIDs are required")

        return jwt

    return inner
