from fastapi import APIRouter, Depends
from fastapi.responses import HTMLResponse

from app.api.api_v1.middleware.jwt import JWT, assert_access_conditions, get_jwt_token
from app.utils.email.email import generate_mock_email_content

router = APIRouter()


@router.get("/")
async def say_hello(
    # jwt: JWT = Depends(
    #     assert_access_conditions(required_scopes=["hello"], require_uids=True)
    # )
):
    # Return the mock email content for now.
    # return {"message": "Hello from Pavo!"}
    # This will return as raw html
    email_html = generate_mock_email_content()
    return HTMLResponse(content=email_html)
