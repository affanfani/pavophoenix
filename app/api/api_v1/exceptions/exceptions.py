from fastapi import HTTPException


# Define some simple exceptions for now, nothing too implementation specific just to see if exceptions work.
class BadRequestException(HTTPException):
    def __init__(self, detail: str = None):
        super().__init__(status_code=400, detail=detail)


class UnauthorizedException(HTTPException):
    def __init__(self, detail: str = None):
        super().__init__(status_code=401, detail=detail, headers={"WWW-Authenticate": "Bearer"})

class InternalException(HTTPException):
    def __init__(self, detail: str = None):
        error_message = "Something went wrong on our end. Please contact us if the issue persists."
        super().__init__(status_code=500, detail=error_message)
