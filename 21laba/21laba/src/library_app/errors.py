class LibraryError(Exception):
    status_code = 400
    error_code = "LIBRARY_ERROR"

    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


class NotFoundError(LibraryError):
    status_code = 404
    error_code = "NOT_FOUND"


class ConflictError(LibraryError):
    status_code = 409
    error_code = "CONFLICT"


class BusinessRuleError(LibraryError):
    status_code = 422
    error_code = "BUSINESS_RULE_VIOLATION"


class ForbiddenError(LibraryError):
    status_code = 403
    error_code = "FORBIDDEN"


class AuthenticationError(LibraryError):
    status_code = 401
    error_code = "AUTHENTICATION_FAILED"
