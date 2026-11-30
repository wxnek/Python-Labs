"""Domain exceptions translated into stable HTTP error responses."""


class LibraryError(Exception):
    """Base class for expected application errors."""


class NotFoundError(LibraryError):
    """Requested entity does not exist."""


class ConflictError(LibraryError):
    """Request conflicts with persisted data or an existing state."""


class BusinessRuleError(LibraryError):
    """Request violates a library business rule."""
