class _InternalError(Exception):
    def __init__(self, detail: str):
        super().__init__(detail)


class Overload(_InternalError):
    def __init__(self, detail: str):
        super().__init__(detail)


class ResourceDuplication(_InternalError):
    """Custom exception for resource duplication.

    Args:
        message (str): The error message indicating the resource already exists.
    """

    def __init__(self, message: str = "Resource already exists."):
        super().__init__(message)


class ResourceNotFound(_InternalError):
    """Custom exception for resource not found.

    Args:
        message (str): The error message indicating the resource does not exist.
    """

    def __init__(self, message: str):
        super().__init__(message)
