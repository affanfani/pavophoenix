# from types import SimpleNamespace

from fastapi import APIRouter, Depends, responses
from sqlalchemy.orm import Session
# from app.core.middleware.oauth import oauth_middleware

from app.db.database import session_scope
from app.templates.unsubscribe_notification import unsubscribe_template
from app.models.unsubscribe_tokens import UnsubscribeToken



router = APIRouter()


@router.get("/{token}", response_class=responses.HTMLResponse)
async def unsubscribe_mail(
    token: str,
    db: Session = Depends(session_scope),
):
    
    # Find the token
    unsubscribe_token = db.query(UnsubscribeToken).filter(UnsubscribeToken.token == token).first()

    if not unsubscribe_token or unsubscribe_token.is_used:
        raise responses.HTTPException(status_code=400, detail="Invalid or expired token.")

    # Mark token as used
    unsubscribe_token.is_used = True
    db.add(unsubscribe_token)
    db.commit()

    # Render the unsubscribe HTML page
    return responses.HTMLResponse(content=unsubscribe_template, status_code=200)