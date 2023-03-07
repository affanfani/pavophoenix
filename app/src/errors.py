class AppError(Exception):
    """Base class for exceptions raised in the application"""

    def __init__(self, message: str = "An error occurred in the application") -> None:
        super().__init__(message)


class NotFoundError(AppError):
    """Exception raised when a requested resource is not found"""

    def __init__(self, message: str = "The requested resource was not found") -> None:
        super().__init__(message)


class BadRequestError(AppError):
    """Exception raised when the client has provided invalid data"""

    def __init__(self, message: str = "The request was invalid") -> None:
        super().__init__(message)


class UnauthorizedError(AppError):
    """Exception raised when the client is not authorized to access a resource"""

    def __init__(self, message: str = "The client is not authorized to access this resource") -> None:
        super().__init__(message)


class ForbiddenError(AppError):
    """Exception raised when the client is forbidden from accessing a resource"""

    def __init__(self, message: str = "The client does not have sufficient permissions to access this resource") -> None:
        super().__init__(message)


class ConflictError(AppError):
    """Exception raised when a request conflicts with a pre-existing resource"""

    def __init__(self, message: str = "The request conflicts with a pre-existing resource") -> None:
        super().__init__(message)

