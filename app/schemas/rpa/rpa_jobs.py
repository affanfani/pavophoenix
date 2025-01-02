from ..base import BaseDTO
from typing import Optional


# RPA-job-application sttus
class rpa_job_application(BaseDTO):
    quote_number: Optional[str] = None
    account_status: Optional[str] = None

# RPA job for account number
class rpa_job_quote(BaseDTO):
    quote_number: Optional[str] = None
    account_number: Optional[str] = None