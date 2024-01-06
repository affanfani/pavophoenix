import os
from typing import Optional
import jwt
from pydantic import BaseModel
from fastapi import Depends, HTTPException, Header, Request
import boto3

s3 = boto3.client("s3", region_name=os.environ.get("AWS_REGION"))

bucket_name = os.environ.get("BUCKET_NAME")
file_name = os.environ.get("FILE_NAME")
download_path = "/tmp/public_key.txt"


class JWT(BaseModel):
    iss: str  # issuer:          a URL or URN to uniquely identify the issuer of the token TODO add example.
    aud: str  # audience:        in this case should always be pavo
    exp: int  # expiry time:     the end of the window when the JWT is valid
    nbf: int  # not-before time: the beginning of the window when the JWT is valid
    iat: int  # issued-at time:  the time when the JWT was issued
    scope: str  # scope of the token
    # Might not be used for now as we dont have a way of persisting this.
    # jti: str  # unique identifier for the token
    # https://pavoinsure.com/agencyContactEmail is the partner agency ID
    agencyContactEmail: Optional[str]
    agencyUID: Optional[str]
    insuredEmail: Optional[str]
    applicationUID: Optional[str]


def decode_jwt(token: str) -> JWT:
    """
    Decode the JWT token and verify its signature.
    """

    s3.download_file(bucket_name, file_name, download_path)
    with open(download_path, "rb") as file:
        # read the public pem key
        data = file.read()
        PUBLIC_KEY = data.decode("utf-8")

        if not data or not PUBLIC_KEY:
            raise HTTPException(
                status_code=401,
                detail="Server misconfigured. Public key missing.",
            )

        # Decode the JWT without verification to get the issuer
        unverified_payload = jwt.decode(token, options={"verify_signature": False})
        issuer = unverified_payload.get("iss")

        # Define a mapping or logic to get the environment variable based on the issuer
        algo_varname = f"PARTNERS_{issuer.upper()}_ALGO"
        pub_key_varname = f"PARTNERS_{issuer.upper()}_PUBLIC_KEY"
        ALGO = os.environ.get(algo_varname, "RS256")
        # PUBLIC_KEY = os.environ.get(pub_key_varname)

        if not PUBLIC_KEY:
            raise HTTPException(
                status_code=401,
                detail=f"Server misconfigured. {pub_key_varname} missing.",
            )

        try:
            # Decode JWT token and verify with the public key
            payload = jwt.decode(token, PUBLIC_KEY, algorithms=[ALGO], audience="pavo")

            return JWT(
                iss=payload["iss"],
                aud=payload["aud"],
                exp=payload["exp"],
                nbf=payload["nbf"],
                iat=payload["iat"],
                scope=payload["scope"],
                agencyUID=payload.get("https://pavoinsure.com/agencyUID"),
                agencyContactEmail=payload.get(
                    "https://pavoinsure.com/agencyContactEmail"
                ),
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
        print("Bearer token missing or malformed.")
        raise HTTPException(
            status_code=401,
            detail="Bearer token missing or malformed.",
        )

    token = auth_token.split(" ")[1]
    return decode_jwt(token)


# Layers on top of the get_jwt_token function to provide access control
def assert_access_conditions(
    required_scopes: list[str],
    required_claims: Optional[list[str]] = [],
):
    def inner(jwt: JWT = Depends(get_jwt_token)):
        # Split the JWT scopes into a list
        jwt_scopes = jwt.scope.split(" ")

        # Check that all required scopes are present in the JWT
        if not all(scope in jwt_scopes for scope in required_scopes):
            raise HTTPException(status_code=403, detail="Permission Denied")

        # Validate application and agency UID if required
        for claim in required_claims:
            try:
                val = getattr(jwt, claim)
                print(jwt)
            except AttributeError as e:
                print(f"attribute {claim} not part of the JWT model")
                raise Exception(f"attribute {claim} not part of the JWT model") from e
            if val is None:
                claims_string = ", ".join(required_claims)
                print(f"JWT requires {claims_string} claim(s)")
                raise HTTPException(
                    status_code=400, detail=f"JWT requires {claims_string} claim(s)"
                )
        return jwt

    return inner


async def verify_token(feathery_token: str = Header(None)):
    if not feathery_token:
        raise HTTPException(status_code=401, detail="Feathery-Token header missing")
    # Add your token validation logic here

    # Check it against hard coded value
    if feathery_token != "E3NwfpGevnkZTEXwDlfBKpvB8BqzHFnMWmNpScDanXo":
        raise HTTPException(status_code=401, detail="Invalid Feathery-Token")

    return feathery_token
