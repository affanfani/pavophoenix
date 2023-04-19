from fastapi import HTTPException


# Define some simple exceptions for now, nothing too implementation specific just to see if exceptions work.
class BadRequestException(HTTPException):
    def __init__(self, detail: str = None):
        super().__init__(status_code=400, detail=detail)


class UnauthorizedException(HTTPException):
    def __init__(self, detail: str = None):
        super().__init__(status_code=401, detail=detail)
