"""Errors raised by services; the API maps them to HTTP status codes."""


class ServiceError(Exception):
    """Base class for expected, user-facing errors (messages are German)."""


class NotFoundError(ServiceError, LookupError):
    """A referenced object does not exist."""


class InvalidRequestError(ServiceError, ValueError):
    """The request is not valid in the current state."""


class ConflictError(ServiceError):
    """The request conflicts with existing data (e.g. deleting a used category)."""
