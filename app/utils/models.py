# TODO Quote, QuoteTerms, PolicyQuote, PatchQuote, ResponseAgreement
# NOTE we *could*, when working with policies and applications,
# capture the intermediary_uid of any general agency on the app,
# and then throw an informative error if they try to include the GA as an intermediary
# but that's more work that might not even be useful, and I just want to get this done.

import decimal, re, json, os
from psycopg import sql
from psycopg.rows import dict_row
from pydantic import EmailStr, validator, PrivateAttr
from typing import Optional, Literal
from enum import Enum
from datetime import date

from . import address, db
from .io import PavoBase
from ksuid import KsuidMs

# NOTE the code where I check the number of intermediaries... this may not be universal for all providers ever.
# (some may allow more... if we even care lol.) we can revisit this later.
# TODO consider FastAPI "response model": https://fastapi.tiangolo.com/tutorial/response-model/
# see https://stackoverflow.com/a/65907609 for inspiration on subclass structure
# request and response types are split out even if they could be collapsed as the same
# this way we don't waste time with CRUD operations when we're simply marshaling return values

context = decimal.getcontext()
context.rounding = decimal.ROUND_HALF_UP
