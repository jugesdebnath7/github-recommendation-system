# test/unit/data/test_extractor.py

from unittest.mock import MagicMock, call

import pytest

from github_recommender.core.exceptions import TableNotFoundError
from github_recommender.data import extractor as extractor_module
from github_recommender.data.extractor import (
    BaseExtractor,
    RepositoryExtractor,
    UserExtractor,
)


# =========================================================
# Fixtures
# =========================================================


@pytest.fixture
def mock_connection():
    """Create a mocked database connection."""

    connection = MagicMock()
    connection.engine = MagicMock()

    return connection


@pytest.fixture
def mock_inspector(monkeypatch):
    """Mock SQLAlchemy inspector."""

    inspector = MagicMock()

    monkeypatch.setattr(
        extractor_module,
        "inspect",
        MagicMock(return_value=inspector),
    )

    return inspector


@pytest.fixture
def base_extractor(mock_connection, mock_inspector):
    """Create BaseExtractor with mocked dependencies."""

    return BaseExtractor(mock_connection)


@pytest.fixture
def mock_execution(base_extractor):
    """Configure mocked SQLAlchemy query execution."""

    db_connection = MagicMock()
    engine_connection = MagicMock()

    db_connection.__enter__.return_value = engine_connection
    db_connection.__exit__.return_value = None

    base_extractor._connection.engine.connect.return_value = (
        db_connection
    )

    return db_connection, engine_connection


# =========================================================
# BaseExtractor initialization
# =========================================================


def test_base_extractor_initialization(
    mock_connection,
    mock_inspector,
):
    """Test BaseExtractor initialization."""

    result = BaseExtractor(mock_connection)

    assert result._connection is mock_connection
    assert result._metadata is not None


# =========================================================
# _get_table tests
# =========================================================


def test_get_table_success(
    base_extractor,
    mock_inspector,
    monkeypatch,
):
    """Test retrieving a table from the requested schema."""

    mock_inspector.has_table.return_value = True

    mock_table = MagicMock()

    table_factory = MagicMock(return_value=mock_table)

    monkeypatch.setattr(
        extractor_module,
        "Table",
        table_factory,
    )

    result = base_extractor._get_table(
        "curated",
        "repositories",
    )

    assert result is mock_table

    mock_inspector.has_table.assert_called_once_with(
        "repositories",
        schema="curated",
    )

    table_factory.assert_called_once_with(
        "repositories",
        base_extractor._metadata,
        schema="curated",
        autoload_with=base_extractor._connection.engine,
        extend_existing=True,
    )


def test_get_table_staging_schema(
    base_extractor,
    mock_inspector,
    monkeypatch,
):
    """Test retrieving a table from staging schema."""

    mock_inspector.has_table.return_value = True

    table_factory = MagicMock()

    monkeypatch.setattr(
        extractor_module,
        "Table",
        table_factory,
    )

    base_extractor._get_table(
        "staging",
        "repositories",
    )

    mock_inspector.has_table.assert_called_once_with(
        "repositories",
        schema="staging",
    )

    assert table_factory.call_args.kwargs["schema"] == "staging"


def test_get_table_curated_schema(
    base_extractor,
    mock_inspector,
    monkeypatch,
):
    """Test retrieving a table from curated schema."""

    mock_inspector.has_table.return_value = True

    table_factory = MagicMock()

    monkeypatch.setattr(
        extractor_module,
        "Table",
        table_factory,
    )

    base_extractor._get_table(
        "curated",
        "repositories",
    )

    mock_inspector.has_table.assert_called_once_with(
        "repositories",
        schema="curated",
    )

    assert table_factory.call_args.kwargs["schema"] == "curated"


def test_get_table_not_found(
    base_extractor,
    mock_inspector,
    monkeypatch,
):
    """Test missing table raises TableNotFoundError."""

    mock_inspector.has_table.return_value = False

    table_factory = MagicMock()

    monkeypatch.setattr(
        extractor_module,
        "Table",
        table_factory,
    )

    with pytest.raises(TableNotFoundError) as exc_info:
        base_extractor._get_table(
            "curated",
            "repositories",
        )

    assert exc_info.value.code == "Table_Not_Found"

    assert exc_info.value.details == {
        "table_name": "repositories",
        "schema": "curated",
    }

    table_factory.assert_not_called()


# =========================================================
# extract_table tests
# =========================================================


def test_extract_table_success(
    base_extractor,
    mock_execution,
    monkeypatch,
):
    """Test successful table extraction."""

    _, engine_connection = mock_execution

    mock_table = MagicMock()
    mock_query = MagicMock()

    monkeypatch.setattr(
        base_extractor,
        "_get_table",
        MagicMock(return_value=mock_table),
    )

    monkeypatch.setattr(
        extractor_module,
        "select",
        MagicMock(return_value=mock_query),
    )

    expected_records = [
        {"id": 1, "name": "repository-one"},
        {"id": 2, "name": "repository-two"},
    ]

    engine_connection.execute.return_value.mappings.return_value = (
        expected_records
    )

    result = base_extractor.extract_table(
        "curated",
        "repositories",
    )

    assert result == expected_records

    base_extractor._get_table.assert_called_once_with(
        "curated",
        "repositories",
    )

    engine_connection.execute.assert_called_once_with(mock_query)


def test_extract_table_empty(
    base_extractor,
    mock_execution,
    monkeypatch,
):
    """Test extracting an empty table."""

    _, engine_connection = mock_execution

    monkeypatch.setattr(
        base_extractor,
        "_get_table",
        MagicMock(return_value=MagicMock()),
    )

    monkeypatch.setattr(
        extractor_module,
        "select",
        MagicMock(return_value=MagicMock()),
    )

    engine_connection.execute.return_value.mappings.return_value = []

    result = base_extractor.extract_table(
        "curated",
        "repositories",
    )

    assert result == []


def test_extract_table_missing_table(
    base_extractor,
    monkeypatch,
):
    """Test missing table exception propagation."""

    monkeypatch.setattr(
        base_extractor,
        "_get_table",
        MagicMock(
            side_effect=TableNotFoundError(
                "Table not found",
                details={
                    "schema": "curated",
                    "table_name": "repositories",
                },
            ),
        ),
    )

    with pytest.raises(TableNotFoundError):
        base_extractor.extract_table(
            "curated",
            "repositories",
        )


def test_extract_table_database_error(
    base_extractor,
    mock_execution,
    monkeypatch,
):
    """Test unexpected database errors propagate."""

    _, engine_connection = mock_execution

    monkeypatch.setattr(
        base_extractor,
        "_get_table",
        MagicMock(return_value=MagicMock()),
    )

    monkeypatch.setattr(
        extractor_module,
        "select",
        MagicMock(return_value=MagicMock()),
    )

    engine_connection.execute.side_effect = RuntimeError(
        "Database connection failed"
    )

    with pytest.raises(
        RuntimeError,
        match="Database connection failed",
    ):
        base_extractor.extract_table(
            "curated",
            "repositories",
        )


# =========================================================
# RepositoryExtractor tests
# =========================================================


def test_repository_extractor_success(
    mock_connection,
    monkeypatch,
):
    """Test extracting all repository tables."""

    monkeypatch.setattr(
        extractor_module,
        "REPOSITORY_MODEL",
        {
            "repository",
            "repository_languages",
            "repository_topics",
        },
    )

    repository_extractor = RepositoryExtractor(mock_connection)

    repository_extractor.extract_table = MagicMock(
        side_effect=[
            [{"id": 1}],
            [{"id": 2}],
            [{"id": 3}],
        ]
    )

    result = repository_extractor.extract_repository_tables(
        schema="curated",
    )

    assert result == {
        "repository": [{"id": 3}],
        "repository_languages": [{"id": 1}],
        "repository_topics": [{"id": 2}],
    }

    assert repository_extractor.extract_table.call_args_list == [
        call("curated", "repository_languages"),
        call("curated", "repository_topics"),
        call("curated", "repository"),
    ]


def test_repository_extractor_staging_schema(
    mock_connection,
    monkeypatch,
):
    """Test repository extraction from staging."""

    monkeypatch.setattr(
        extractor_module,
        "REPOSITORY_MODEL",
        {"repository"},
    )

    repository_extractor = RepositoryExtractor(mock_connection)

    repository_extractor.extract_table = MagicMock(
        return_value=[{"id": 1}],
    )

    result = repository_extractor.extract_repository_tables(
        schema="staging",
    )

    assert result == {
        "repository": [{"id": 1}],
    }

    repository_extractor.extract_table.assert_called_once_with(
        "staging",
        "repository",
    )


def test_repository_extractor_skips_missing_table(
    mock_connection,
    monkeypatch,
):
    """Test missing repository tables are skipped."""

    monkeypatch.setattr(
        extractor_module,
        "REPOSITORY_MODEL",
        {"repository", "repository_topics"},
    )

    repository_extractor = RepositoryExtractor(mock_connection)

    repository_extractor.extract_table = MagicMock(
        side_effect=[
            TableNotFoundError(
                "Table not found",
                details={"schema": "curated"},
            ),
            [{"id": 1}],
        ]
    )

    result = repository_extractor.extract_repository_tables(
        schema="curated",
    )

    assert result == {
        "repository_topics": [{"id": 1}],
    }


def test_repository_extractor_propagates_unexpected_error(
    mock_connection,
    monkeypatch,
):
    """Test unexpected errors propagate."""

    monkeypatch.setattr(
        extractor_module,
        "REPOSITORY_MODEL",
        {"repository"},
    )

    repository_extractor = RepositoryExtractor(mock_connection)

    repository_extractor.extract_table = MagicMock(
        side_effect=RuntimeError("Database failure"),
    )

    with pytest.raises(RuntimeError, match="Database failure"):
        repository_extractor.extract_repository_tables(
            schema="curated",
        )


# =========================================================
# UserExtractor tests
# =========================================================


def test_user_extractor_success(
    mock_connection,
    monkeypatch,
):
    """Test extracting all user tables."""

    monkeypatch.setattr(
        extractor_module,
        "USER_MODEL",
        {
            "users",
            "followers",
            "following",
        },
    )

    user_extractor = UserExtractor(mock_connection)

    user_extractor.extract_table = MagicMock(
        side_effect=[
            [{"id": 1}],
            [{"id": 2}],
            [{"id": 3}],
        ]
    )

    result = user_extractor.extract_user_tables(
        schema="curated",
    )

    assert result == {
        "followers": [{"id": 1}],
        "following": [{"id": 2}],
        "users": [{"id": 3}],
    }

    assert user_extractor.extract_table.call_args_list == [
        call("curated", "followers"),
        call("curated", "following"),
        call("curated", "users"),
    ]


def test_user_extractor_staging_schema(
    mock_connection,
    monkeypatch,
):
    """Test user extraction from staging."""

    monkeypatch.setattr(
        extractor_module,
        "USER_MODEL",
        {"users"},
    )

    user_extractor = UserExtractor(mock_connection)

    user_extractor.extract_table = MagicMock(
        return_value=[{"id": 1}],
    )

    result = user_extractor.extract_user_tables(
        schema="staging",
    )

    assert result == {
        "users": [{"id": 1}],
    }

    user_extractor.extract_table.assert_called_once_with(
        "staging",
        "users",
    )


def test_user_extractor_skips_missing_table(
    mock_connection,
    monkeypatch,
):
    """Test missing user tables are skipped."""

    monkeypatch.setattr(
        extractor_module,
        "USER_MODEL",
        {"users", "followers"},
    )

    user_extractor = UserExtractor(mock_connection)

    user_extractor.extract_table = MagicMock(
        side_effect=[
            TableNotFoundError("Table not found"),
            [{"id": 1}],
        ]
    )

    result = user_extractor.extract_user_tables(
        schema="curated",
    )

    assert result == {
        "users": [{"id": 1}],
    }


def test_user_extractor_propagates_unexpected_error(
    mock_connection,
    monkeypatch,
):
    """Test unexpected user extraction errors propagate."""

    monkeypatch.setattr(
        extractor_module,
        "USER_MODEL",
        {"users"},
    )

    user_extractor = UserExtractor(mock_connection)

    user_extractor.extract_table = MagicMock(
        side_effect=RuntimeError("Database failure"),
    )

    with pytest.raises(RuntimeError, match="Database failure"):
        user_extractor.extract_user_tables(
            schema="curated",
        )


def test_same_table_exists_only_in_staging(
    base_extractor,
    mock_inspector,
    monkeypatch,
):
    """Verify table lookup respects the requested schema."""

    mock_inspector.has_table.side_effect = (
        lambda table_name, schema=None: schema == "staging"
    )

    monkeypatch.setattr(
        extractor_module,
        "Table",
        MagicMock(return_value=MagicMock()),
    )

    # The table exists in staging.
    result = base_extractor._get_table(
        "staging",
        "repositories",
    )

    assert result is not None

    # The same table does not exist in curated.
    with pytest.raises(TableNotFoundError) as exc_info:
        base_extractor._get_table(
            "curated",
            "repositories",
        )

    assert exc_info.value.details == {
        "table_name": "repositories",
        "schema": "curated",
    }

    assert mock_inspector.has_table.call_args_list == [
        call("repositories", schema="staging"),
        call("repositories", schema="curated"),
    ]
