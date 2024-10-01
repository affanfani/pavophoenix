from fastapi import HTTPException

class GeneralException(HTTPException):
    def __init__(self, status_code: int = 400, detail: str = None):
        super().__init__(status_code=status_code, detail=detail)

class BadRequestException(HTTPException):
    def __init__(self, detail: str = None):
        super().__init__(status_code=400, detail=detail)

class UnauthorizedException(HTTPException):
    def __init__(self, detail: str = None):
        super().__init__(status_code=401, detail=detail, headers={"WWW-Authenticate": "Bearer"})

class NotFoundException(HTTPException):
    def __init__(self, detail: str = None):
        super().__init__(status_code=404, detail=detail)

class ExistsException(HTTPException):
    def __init__(self, detail: str = None):
        super().__init__(status_code=409, detail=detail)

class InternalException(HTTPException):
    def __init__(self, detail: str = None):
        error_message = "Something went wrong on our end. Please contact us if the issue persists."
        super().__init__(status_code=500, detail=error_message)
