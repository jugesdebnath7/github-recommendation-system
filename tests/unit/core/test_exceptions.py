# test/unit/core/test_exceptions.py

import pytest

from github_recommender.core.exceptions import (
    BaseExceptionError,
    DatabaseConnectionError,
    DatabasePermissionError,
    TableNotFoundError,
)


# =========================================================
# BaseExceptionError
# =========================================================


def test_base_exception_default_initialization():
    exception = BaseExceptionError("Application failed")

    assert exception.message == "Application failed"
    assert exception.code == "Application_Error"
    assert exception.details == {}
    assert exception.args == ("Application failed",)


def test_base_exception_custom_code():
    exception = BaseExceptionError(
        "Application failed",
        code="CUSTOM_ERROR",
    )

    assert exception.code == "CUSTOM_ERROR"


def test_base_exception_custom_details():
    details = {
        "module": "extractor",
        "operation": "extract",
    }

    exception = BaseExceptionError(
        "Extraction failed",
        details=details,
    )

    assert exception.details == details


def test_base_exception_empty_details():
    exception = BaseExceptionError(
        "Application failed",
        details={},
    )

    assert exception.details == {}


@pytest.mark.parametrize(
    "message",
    ["", " ", "\t", "\n"],
)
def test_base_exception_rejects_empty_message(message):
    with pytest.raises(ValueError):
        BaseExceptionError(message)


@pytest.mark.parametrize(
    "code",
    ["", " ", "\t"],
)
def test_base_exception_rejects_empty_code(code):
    with pytest.raises(ValueError):
        BaseExceptionError(
            "Application failed",
            code=code,
        )


@pytest.mark.parametrize(
    "details",
    [
        [],
        "invalid",
        123,
        False,
    ],
)
def test_base_exception_rejects_invalid_details(details):
    with pytest.raises(TypeError):
        BaseExceptionError(
            "Application failed",
            details=details,
        )


# =========================================================
# Defensive copying
# =========================================================


def test_exception_deepcopies_input_details():
    details = {
        "database": {
            "schema": "curated",
        }
    }

    exception = BaseExceptionError(
        "Extraction failed",
        details=details,
    )

    details["database"]["schema"] = "staging"

    assert exception.details["database"]["schema"] == "curated"


def test_exception_details_property_returns_copy():
    exception = BaseExceptionError(
        "Extraction failed",
        details={"schema": "curated"},
    )

    details = exception.details
    details["schema"] = "staging"

    assert exception.details == {"schema": "curated"}


def test_exception_to_dict_returns_copy():
    exception = BaseExceptionError(
        "Extraction failed",
        details={
            "schema": "curated",
        },
    )

    result = exception.to_dict()
    result["details"]["schema"] = "staging"

    assert exception.details == {"schema": "curated"}


# =========================================================
# Serialization
# =========================================================


def test_exception_to_dict():
    exception = BaseExceptionError(
        "Extraction failed",
        code="EXTRACTION_ERROR",
        details={
            "schema": "curated",
            "table_name": "repositories",
        },
    )

    assert exception.to_dict() == {
        "type": "BaseExceptionError",
        "message": "Extraction failed",
        "code": "EXTRACTION_ERROR",
        "details": {
            "schema": "curated",
            "table_name": "repositories",
        },
    }


def test_exception_string_representation():
    exception = BaseExceptionError(
        "Extraction failed",
        code="EXTRACTION_ERROR",
        details={"schema": "curated"},
    )

    assert str(exception) == (
        "Extraction failed "
        "(code=EXTRACTION_ERROR, details={'schema': 'curated'})"
    )


# =========================================================
# Custom exception classes
# =========================================================


@pytest.mark.parametrize(
    ("exception_class", "expected_code"),
    [
        (
            DatabaseConnectionError,
            "Database_Connection_Error",
        ),
        (
            DatabasePermissionError,
            "Database_Permission_Error",
        ),
        (
            TableNotFoundError,
            "Table_Not_Found",
        ),
    ],
)
def test_custom_exception_default_codes(
    exception_class,
    expected_code,
):
    exception = exception_class("Something went wrong")

    assert exception.code == expected_code
    assert isinstance(exception, BaseExceptionError)
    assert isinstance(exception, Exception)


def test_database_connection_error_custom_code():
    exception = DatabaseConnectionError(
        "Connection failed",
        code="DB_CONNECTION_FAILED",
    )

    assert exception.code == "DB_CONNECTION_FAILED"


def test_database_permission_error_details():
    exception = DatabasePermissionError(
        "Permission denied",
        details={"operation": "SELECT"},
    )

    assert exception.details == {"operation": "SELECT"}


def test_table_not_found_error_details():
    exception = TableNotFoundError(
        "Table not found",
        details={
            "schema": "curated",
            "table_name": "repositories",
        },
    )

    assert exception.details == {
        "schema": "curated",
        "table_name": "repositories",
    }


@pytest.mark.parametrize(
    "exception_class",
    [
        DatabaseConnectionError,
        DatabasePermissionError,
        TableNotFoundError,
    ],
)
def test_custom_exception_custom_code(exception_class):
    exception = exception_class(
        "Custom error",
        code="CUSTOM_CODE",
    )

    assert exception.code == "CUSTOM_CODE"
