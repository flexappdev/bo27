"""
BO27 Custom Exceptions
"""


class BO27Error(Exception):
    """Base exception for BO27"""

    def __init__(self, message: str, details: dict | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.details = details or {}


class DatabaseError(BO27Error):
    """Database operation error"""

    pass


class ContentGenerationError(BO27Error):
    """Content generation failure"""

    pass


class DeploymentError(BO27Error):
    """Deployment operation failure"""

    pass


class SchedulerError(BO27Error):
    """Scheduler operation failure"""

    pass


class ExternalAPIError(BO27Error):
    """External API call failure"""

    def __init__(
        self,
        message: str,
        api_name: str,
        status_code: int | None = None,
        response_body: str | None = None,
    ) -> None:
        super().__init__(message, {"api": api_name, "status_code": status_code})
        self.api_name = api_name
        self.status_code = status_code
        self.response_body = response_body


class ValidationError(BO27Error):
    """Input validation error"""

    def __init__(self, message: str, field: str | None = None) -> None:
        super().__init__(message, {"field": field} if field else None)
        self.field = field
