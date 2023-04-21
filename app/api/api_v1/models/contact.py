from typing import Optional
from pydantic import EmailStr, validator
from app.utils.io import PavoBase

from app.utils.models import validate_phone


class Contact(PavoBase):
    # sometimes it's just for reference and maybe matching
    name: Optional[str]
    phone: Optional[str]
    fax: Optional[str]
    email: Optional[EmailStr]

    @validator("phone")
    def check_phone(cls, v):
        return validate_phone(v)

    @validator("fax")
    def check_fax(cls, v):
        return validate_phone(v, type="fax")

    @validator("email")
    def check_email(cls, v):
        return v.lower()


class ReachableContact(Contact):
    """Name, phone, and email are required for agencies and insureds.
    Contact info for other entities is sometimes spotty."""

    # this is for cases where you actually may have to contact them,
    # so we want to enforce that you'll have name, phone, and email
    name: str
    phone: str
    email: EmailStr
