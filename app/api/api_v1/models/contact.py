import re
from typing import Any, Optional
from pydantic import EmailStr, validator
from . import base


class BaseContact(base.PavoBase):
    # sometimes we use contacts just for reference and maybe matching
    # in those cases everything is actually optional
    name: Optional[str]
    phone: Optional[str]
    fax: Optional[str]
    email: Optional[EmailStr]


class ContactRequestDTO(BaseContact, base.DTO):
    @validator("phone", "fax")
    def check_phone(cls, v):
        return validate_phone(v)

    @validator("email")
    def check_email(cls, v):
        # let's standardize emails
        # who TF uses capital letters in emails in the year of our lord 2023
        return v.lower()


class ReachableContactRequestDTO(ContactRequestDTO):
    """Name, phone, and email are required for agencies and insureds.
    Contact info for other entities is sometimes spotty."""

    # this is for cases where you actually may have to contact them,
    # so we want to enforce that you'll have name, phone, and email
    name: str
    phone: str
    email: EmailStr


class ContactResponseDTO(BaseContact, base.DTO):
    # no difference from internal really
    # JONAH genuinely curious your thinking: is there value in just following a pattern? DTOs in and out, thing itself in the middle?
    pass


class ReachableContactResponseDTO(ContactResponseDTO):
    """Name, phone, and email are required for agencies and insureds.
    Contact info for other entities is sometimes spotty."""

    # this is for cases where you actually may have to contact them,
    # so we want to enforce that you'll have name, phone, and email
    name: str
    phone: str
    email: EmailStr


class Contact(BaseContact):
    @classmethod
    def from_dto(cls, obj: ContactRequestDTO):
        # if there was ever some conversion to think about with contacts, we'd do it here
        # otherwise it's very very simple
        return cls(**obj.dict())

    def to_dto(self) -> ContactResponseDTO:
        # if there was ever some conversion to think about with contacts, we'd do it here
        # otherwise it's very very simple
        return ContactResponseDTO(**self.dict())

    def to_record(self) -> str:
        # "contact" objects are saved to the database as a JSON string
        return self.json()


class ReachableContact(Contact):
    @classmethod
    def from_dto(cls, obj: ReachableContactRequestDTO):
        # if there was ever some conversion to think about with contacts, we'd do it here
        # otherwise it's very very simple
        return cls(**obj.dict())

    def to_dto(self) -> ReachableContactResponseDTO:
        # if there was ever some conversion to think about with contacts, we'd do it here
        # otherwise it's very very simple
        return ReachableContactResponseDTO(**self.dict())


# JONAH lol I don't actually remember if I had this here and you refactored it out,
# or if I had it elsewhere in the first place (this latter is what I'm thinking)
# anyway I realize we only really use phone numbers as part of a contact!
# might as well keep it here!
def validate_phone(phone: Optional[str]) -> Optional[str]:
    if phone is None:
        return phone

    m = re_phone.match(phone)
    if m is None:
        raise ValueError(
            f"phone or fax number {phone} must have 10 digits "
            "in groups of 3, 4, and 4, respectively, "
            "and cannot start with a zero or one"
        )

    # this is a standard, legible format for US phone numbers
    return "({0}) {1}-{2}".format(*m.groups())


# TODO currently phone validation is US-only
# US area codes cannot start with 0 or 1 (https://en.wikipedia.org/wiki/Category:Area_codes_in_the_United_States)
# this takes any format at all: parens, dashes, periods, spaces.
# it only has to have 10 digits grouped as 3-3-4.
re_phone = re.compile(r".*([2-9]\d{2}).*(\d{3}).*(\d{4})")
