# src/github_recommender/core/exceptions.py

from __future__ import annotations

from copy import deepcopy
from typing import Any


class BaseExceptionError(Exception):
    """Base exception for the GitHub Recommender System."""

    DEFAULT_CODE = "Application_Error"

    def __init__(
        self,
        message: str,
        *,
        code: str | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        
        super().__init__(message)

        if not isinstance(message, str) or not message.strip():
            raise ValueError("Exception message cannot be empty.")

        if code is not None and (
            not isinstance(code, str) or not code.strip()
        ):
            raise ValueError("Exception code cannot be empty.")

        if details is not None and not isinstance(details, dict):
            raise TypeError("Exception details must be a dictionary.")

        self._message = message
        self._code = (
            code if code is not None else self.DEFAULT_CODE
        )
        self._details = deepcopy(details) if details is not None else {}

    @property
    def message(self) -> str:
        """Return the exception message."""

        return self._message

    @property
    def code(self) -> str:
        """Return the exception code."""

        return self._code

    @property
    def details(self) -> dict[str, Any]:
        """Return a defensive copy of exception details."""

        return deepcopy(self._details)

    def to_dict(self) -> dict[str, Any]:
        """Return a defensive structured representation."""

        return {
            "type": type(self).__name__,
            "message": self.message,
            "code": self.code,
            "details": self.details,
        }

    def __str__(self) -> str:
        return (
            f"{self._message} "
            f"(code={self._code}, details={self._details})"
        )


class DatabaseConnectionError(BaseExceptionError):
    """Exception raised for database connection failures."""

    DEFAULT_CODE = "Database_Connection_Error"


class DatabasePermissionError(BaseExceptionError):
    """Exception raised for database permission errors."""

    DEFAULT_CODE = "Database_Permission_Error"


class TableNotFoundError(BaseExceptionError):
    """Exception raised when a database table is not found."""

    DEFAULT_CODE = "Table_Not_Found"
