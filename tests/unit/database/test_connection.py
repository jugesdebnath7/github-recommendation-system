# test/unit/database/test_connection.py

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from sqlalchemy.exc import OperationalError

from github_recommender.database.connection import (
    DatabaseConnection,
)


@pytest.fixture
def settings() -> SimpleNamespace:
    """Provide mocked database settings."""
    return SimpleNamespace(
        database=SimpleNamespace(
            dsn="postgresql+psycopg://user:password@localhost:5432/test_db",
            pool_size=5,
            pool_recycle=1800,
            pool_timeout=30,
            max_overflow=10,
        ),
        log_level="INFO",
    )


@pytest.fixture
def database(settings: SimpleNamespace) -> DatabaseConnection:
    """Provide a DatabaseConnection instance."""
    return DatabaseConnection(settings)


@pytest.fixture
def mock_engine(mocker: pytest.MockerFixture) -> MagicMock:
    """Provide a mocked SQLAlchemy engine."""
    engine = MagicMock()

    connection = MagicMock()
    engine.connect.return_value.__enter__.return_value = connection

    return engine


# ---------------------------------------------------------
# Engine property tests
# ---------------------------------------------------------


def test_engine_raises_when_not_initialized(
    database: DatabaseConnection,
) -> None:
    """Engine property should reject uninitialized access."""

    with pytest.raises(RuntimeError, match="not initialized"):
        _ = database.engine


# ---------------------------------------------------------
# Connection initialization tests
# ---------------------------------------------------------


def test_connect_creates_engine(
    database: DatabaseConnection,
    mocker: pytest.MockerFixture,
    mock_engine: MagicMock,
) -> None:
    """Connect should create and initialize the engine."""

    create_engine = mocker.patch(
        "github_recommender.database.connection.create_engine",
        return_value=mock_engine,
    )

    result = database.connect()

    assert result is database
    assert database.engine is mock_engine

    create_engine.assert_called_once()

    mock_engine.connect.assert_called_once()

    mock_engine.connect.return_value.__enter__.return_value.execute.assert_called_once()


def test_connect_reuses_existing_engine(
    database: DatabaseConnection,
    mocker: pytest.MockerFixture,
    mock_engine: MagicMock,
) -> None:
    """Repeated connect calls should reuse the existing engine."""

    create_engine = mocker.patch(
        "github_recommender.database.connection.create_engine",
        return_value=mock_engine,
    )

    database.connect()
    database.connect()

    create_engine.assert_called_once()
    mock_engine.connect.assert_called_once()


def test_connect_disposes_engine_on_failure(
    database: DatabaseConnection,
    mocker: pytest.MockerFixture,
    mock_engine: MagicMock,
) -> None:
    """Failed initialization should dispose the engine."""

    mock_engine.connect.side_effect = OperationalError(
        "SELECT 1",
        {},
        Exception("Database unavailable"),
    )

    mocker.patch(
        "github_recommender.database.connection.create_engine",
        return_value=mock_engine,
    )

    with pytest.raises(OperationalError):
        database.connect()

    mock_engine.dispose.assert_called_once()

    with pytest.raises(RuntimeError):
        _ = database.engine


def test_connect_does_not_store_engine_on_failure(
    database: DatabaseConnection,
    mocker: pytest.MockerFixture,
    mock_engine: MagicMock,
) -> None:
    """Failed initialization must leave engine uninitialized."""

    mock_engine.connect.side_effect = RuntimeError(
        "Unexpected connection failure"
    )

    mocker.patch(
        "github_recommender.database.connection.create_engine",
        return_value=mock_engine,
    )

    with pytest.raises(RuntimeError):
        database.connect()

    assert database._engine is None
    mock_engine.dispose.assert_called_once()


# ---------------------------------------------------------
# Health check tests
# ---------------------------------------------------------


def test_health_check_returns_true(
    database: DatabaseConnection,
    mocker: pytest.MockerFixture,
    mock_engine: MagicMock,
) -> None:
    """Successful health check should return True."""

    mocker.patch(
        "github_recommender.database.connection.create_engine",
        return_value=mock_engine,
    )

    database.connect()

    result = database.health_check()

    assert result is True
    assert mock_engine.connect.call_count == 2


def test_health_check_returns_false_on_sqlalchemy_error(
    database: DatabaseConnection,
    mocker: pytest.MockerFixture,
    mock_engine: MagicMock,
) -> None:
    """SQLAlchemy errors should result in False."""

    mocker.patch(
        "github_recommender.database.connection.create_engine",
        return_value=mock_engine,
    )

    database.connect()

    mock_engine.connect.side_effect = OperationalError(
        "SELECT 1",
        {},
        Exception("Database unavailable"),
    )

    result = database.health_check()

    assert result is False


def test_health_check_propagates_unexpected_exception(
    database: DatabaseConnection,
    mocker: pytest.MockerFixture,
    mock_engine: MagicMock,
) -> None:
    """Unexpected exceptions should not be silently swallowed."""

    mocker.patch(
        "github_recommender.database.connection.create_engine",
        return_value=mock_engine,
    )

    database.connect()

    mock_engine.connect.side_effect = RuntimeError(
        "Unexpected failure"
    )

    with pytest.raises(RuntimeError, match="Unexpected failure"):
        database.health_check()


def test_health_check_returns_false_when_engine_not_initialized(
    database: DatabaseConnection,
) -> None:
    """Health check should return False without an initialized engine."""

    assert database.health_check() is False


# ---------------------------------------------------------
# Connection cleanup tests
# ---------------------------------------------------------

def test_close_disposes_engine(
    database: DatabaseConnection,
    mocker: pytest.MockerFixture,
    mock_engine: MagicMock,
) -> None:
    """Close should dispose the engine."""

    mocker.patch(
        "github_recommender.database.connection.create_engine",
        return_value=mock_engine,
    )

    database.connect()
    database.close()

    mock_engine.dispose.assert_called_once()

    assert database._engine is None


def test_close_without_initialized_engine(
    database: DatabaseConnection,
    mocker: pytest.MockerFixture,
) -> None:
    """Close should safely handle an uninitialized engine."""

    dispose = mocker.patch.object(
        database,
        "_engine",
        None,
    )

    database.close()

    assert dispose is None


def test_close_is_idempotent(
    database: DatabaseConnection,
    mocker: pytest.MockerFixture,
    mock_engine: MagicMock,
) -> None:
    """Repeated close calls should not dispose twice."""

    mocker.patch(
        "github_recommender.database.connection.create_engine",
        return_value=mock_engine,
    )

    database.connect()

    database.close()
    database.close()

    mock_engine.dispose.assert_called_once()


# ---------------------------------------------------------
# Context manager tests
# ---------------------------------------------------------

def test_context_manager_initializes_and_closes(
    database: DatabaseConnection,
    mocker: pytest.MockerFixture,
    mock_engine: MagicMock,
) -> None:
    """Context manager should initialize and release resources."""

    mocker.patch(
        "github_recommender.database.connection.create_engine",
        return_value=mock_engine,
    )

    with database as connection:
        assert connection is database
        assert database.engine is mock_engine

    mock_engine.dispose.assert_called_once()

    assert database._engine is None


def test_context_manager_closes_on_exception(
    database: DatabaseConnection,
    mocker: pytest.MockerFixture,
    mock_engine: MagicMock,
) -> None:
    """Context manager should release resources after exceptions."""

    mocker.patch(
        "github_recommender.database.connection.create_engine",
        return_value=mock_engine,
    )

    with pytest.raises(ValueError):
        with database:
            raise ValueError("Application error")

    mock_engine.dispose.assert_called_once()

    assert database._engine is None


def test_context_manager_propagates_initialization_failure(
    database: DatabaseConnection,
    mocker: pytest.MockerFixture,
    mock_engine: MagicMock,
) -> None:
    """Context entry should propagate initialization errors."""

    mock_engine.connect.side_effect = OperationalError(
        "SELECT 1",
        {},
        Exception("Connection refused"),
    )

    mocker.patch(
        "github_recommender.database.connection.create_engine",
        return_value=mock_engine,
    )

    with pytest.raises(OperationalError):
        with database:
            pass

    mock_engine.dispose.assert_called_once()


# ---------------------------------------------------------
# SQLAlchemy configuration tests
# ---------------------------------------------------------

def test_connect_uses_expected_pool_configuration(
    database: DatabaseConnection,
    mocker: pytest.MockerFixture,
    mock_engine: MagicMock,
) -> None:
    """Connect should forward pool settings to create_engine."""

    create_engine = mocker.patch(
        "github_recommender.database.connection.create_engine",
        return_value=mock_engine,
    )

    database.connect()

    create_engine.assert_called_once_with(
        database._settings.database.dsn,
        pool_pre_ping=True,
        pool_size=5,
        pool_recycle=1800,
        pool_timeout=30,
        max_overflow=10,
        echo=False,
    )


def test_connect_enables_echo_in_debug_mode(
    settings: SimpleNamespace,
    mocker: pytest.MockerFixture,
    mock_engine: MagicMock,
) -> None:
    """Debug logging should enable SQLAlchemy echo."""

    settings.log_level = "DEBUG"

    database = DatabaseConnection(settings)

    create_engine = mocker.patch(
        "github_recommender.database.connection.create_engine",
        return_value=mock_engine,
    )

    database.connect()

    assert create_engine.call_args.kwargs["echo"] is True


def test_connect_disables_echo_in_non_debug_mode(
    settings: SimpleNamespace,
    mocker: pytest.MockerFixture,
    mock_engine: MagicMock,
) -> None:
    """Non-debug logging should disable SQLAlchemy echo."""

    settings.log_level = "WARNING"

    database = DatabaseConnection(settings)

    create_engine = mocker.patch(
        "github_recommender.database.connection.create_engine",
        return_value=mock_engine,
    )

    database.connect()

    assert create_engine.call_args.kwargs["echo"] is False
