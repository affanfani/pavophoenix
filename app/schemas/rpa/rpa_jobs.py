from ..base import BaseDTO
from typing import Optional
from datetime import datetime


# RPA-job-application sttus
class RpaJobApplication(BaseDTO):
    quote_number: Optional[str] = None
    account_status: Optional[str] = None
    status_effective_date: Optional[datetime] = None

# RPA job for account number
class RpaJobQuote(BaseDTO):
    quote_number: Optional[str] = None
    account_number: Optional[str] = None

# schema for the RPA-job api
class RpaAccountDetails(BaseDTO):
    provider_name: str
    quote_data: RpaJobQuote
