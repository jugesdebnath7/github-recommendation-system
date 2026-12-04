# test/unit/data/test_extractor.py


"""Tests for GitHub repository and user database extractors."""

from collections.abc import Iterator
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from sqlalchemy import (
    MetaData,
    Table,
    Column,
    Integer,
    String,
    create_engine,
    insert,
)
from sqlalchemy.exc import SQLAlchemyError

from github_recommender.core.exceptions import TableNotFoundError
from github_recommender.data.extractor import (
    DEFAULT_BATCH_SIZE,
    BaseExtractor,
    RepositoryExtractor,
    UserExtractor,
)


@pytest.fixture
def engine():
    """Create an in-memory SQLite engine."""
    database_engine = create_engine("sqlite:///:memory:")

    yield database_engine

    database_engine.dispose()


@pytest.fixture
def connection(engine):
    """Provide a lightweight database connection manager."""
    return SimpleNamespace(engine=engine)


@pytest.fixture
def sample_table(engine):
    """Create a sample table containing five records."""
    metadata = MetaData()

    table = Table(
        "repositories",
        metadata,
        Column("id", Integer, primary_key=True),
        Column("name", String(100), nullable=False),
    )

    metadata.create_all(engine)

    with engine.begin() as database_connection:
        database_connection.execute(
            insert(table),
            [
                {"id": 1, "name": "repo-1"},
                {"id": 2, "name": "repo-2"},
                {"id": 3, "name": "repo-3"},
                {"id": 4, "name": "repo-4"},
                {"id": 5, "name": "repo-5"},
            ],
        )

    return table


@pytest.fixture
def extractor(connection, sample_table):
    """Create a base extractor for the sample table."""
    return BaseExtractor(
        connection=connection,
        tables=["repositories"],
        batch_size=2,
    )


# ------------------------------------------------------------------
# Initialization
# ------------------------------------------------------------------


class TestBaseExtractorInitialization:
    """Tests for BaseExtractor initialization."""

    def test_initializes_with_valid_configuration(
        self,
        connection,
    ):
        extractor = BaseExtractor(
            connection=connection,
            tables=["repositories", "users"],
            batch_size=500,
        )

        assert extractor._connection is connection
        assert extractor._tables == frozenset(
            {"repositories", "users"}
        )
        assert extractor._batch_size == 500

    def test_uses_default_batch_size(self, connection):
        extractor = BaseExtractor(
            connection=connection,
            tables=["repositories"],
        )

        assert extractor._batch_size == DEFAULT_BATCH_SIZE

    def test_accepts_empty_table_configuration(self, connection):
        extractor = BaseExtractor(
            connection=connection,
            tables=[],
        )

        assert extractor._tables == frozenset()

    @pytest.mark.parametrize(
        "batch_size",
        [0, -1, -100, True, False, 1.5, "100", None],
    )
    def test_rejects_invalid_batch_size(
        self,
        connection,
        batch_size,
    ):
        with pytest.raises(
            ValueError,
            match="batch_size must be a positive integer",
        ):
            BaseExtractor(
                connection=connection,
                tables=["repositories"],
                batch_size=batch_size,
            )

    @pytest.mark.parametrize(
        "tables",
        [
            [""],
            ["   "],
            [None],
            [123],
        ],
    )
    def test_rejects_invalid_table_names(
        self,
        connection,
        tables,
    ):
        with pytest.raises(
            ValueError,
            match="Table names must be non-empty strings",
        ):
            BaseExtractor(
                connection=connection,
                tables=tables,
            )


# ------------------------------------------------------------------
# Batch-size validation
# ------------------------------------------------------------------


class TestBatchSizeValidation:
    """Tests for batch-size validation."""

    @pytest.mark.parametrize(
        "batch_size",
        [1, 10, 100, 1000],
    )
    def test_accepts_positive_batch_sizes(self, batch_size):
        BaseExtractor._validate_batch_size(batch_size)

    @pytest.mark.parametrize(
        "batch_size",
        [0, -1, True, False, 1.5, "10"],
    )
    def test_rejects_invalid_batch_sizes(self, batch_size):
        with pytest.raises(
            ValueError,
            match="batch_size must be a positive integer",
        ):
            BaseExtractor._validate_batch_size(batch_size)


# ------------------------------------------------------------------
# Table reflection
# ------------------------------------------------------------------


class TestTableReflection:
    """Tests for schema-aware table reflection."""

    def test_reflects_existing_table(self, extractor):
        table = extractor._get_table(
            schema="main",
            table_name="repositories",
        )

        assert table.name == "repositories"
        assert table.schema == "main"
        assert "id" in table.columns
        assert "name" in table.columns

    def test_raises_when_table_does_not_exist(self, extractor):
        with pytest.raises(
            TableNotFoundError,
            match="does not exist",
        ) as exc_info:
            extractor._get_table(
                schema="main",
                table_name="missing_table",
            )

        assert exc_info.value.details == {
            "table_name": "missing_table",
            "schema": "main",
        }

    
    def test_raises_when_table_disappears_during_reflection(
        self,
        extractor,
        monkeypatch,
    ):
        from sqlalchemy.exc import NoSuchTableError

        from github_recommender.data.extractor import Table

        monkeypatch.setattr(
            "github_recommender.data.extractor.inspect",
            lambda engine: SimpleNamespace(
                has_table=lambda table_name, schema=None: True,
            ),
        )

        def raise_no_such_table(*args, **kwargs):
            raise NoSuchTableError("repositories")

        monkeypatch.setattr(
            Table,
            "__new__",
            staticmethod(raise_no_such_table),
        )

        with pytest.raises(
            TableNotFoundError,
            match="does not exist",
        ) as exc_info:
            extractor._get_table(
                schema="main",
                table_name="repositories",
            )

        assert exc_info.value.details == {
            "table_name": "repositories",
            "schema": "main",
        }



# ------------------------------------------------------------------
# Extraction
# ------------------------------------------------------------------


class TestExtraction:
    """Tests for database record extraction."""

    def test_extracts_all_records(self, extractor):
        result = extractor.extract(schema="main")

        assert "repositories" in result
        assert len(result["repositories"]) == 5

        assert result["repositories"] == [
            {"id": 1, "name": "repo-1"},
            {"id": 2, "name": "repo-2"},
            {"id": 3, "name": "repo-3"},
            {"id": 4, "name": "repo-4"},
            {"id": 5, "name": "repo-5"},
        ]

    def test_extracts_records_in_multiple_batches(
        self,
        extractor,
    ):
        result = extractor.extract(schema="main")

        # Five records with batch size two require three batches.
        assert len(result["repositories"]) == 5

    def test_extracts_records_with_runtime_batch_size_override(
        self,
        extractor,
    ):
        result = extractor.extract(
            schema="main",
            batch_size=3,
        )

        assert len(result["repositories"]) == 5

    def test_uses_instance_batch_size_when_override_is_none(
        self,
        extractor,
    ):
        result = extractor.extract(
            schema="main",
            batch_size=None,
        )

        assert len(result["repositories"]) == 5

    def test_extracts_empty_table(self, connection, engine):
        metadata = MetaData()

        Table(
            "empty_repositories",
            metadata,
            Column("id", Integer, primary_key=True),
            Column("name", String(100)),
        )

        metadata.create_all(engine)

        extractor = BaseExtractor(
            connection=connection,
            tables=["empty_repositories"],
            batch_size=2,
        )

        result = extractor.extract(schema="main")

        assert result == {
            "empty_repositories": [],
        }

    def test_extracts_multiple_tables(self, connection, engine):
        metadata = MetaData()

        repositories = Table(
            "repositories",
            metadata,
            Column("id", Integer, primary_key=True),
            Column("name", String(100)),
        )

        users = Table(
            "users",
            metadata,
            Column("id", Integer, primary_key=True),
            Column("username", String(100)),
        )

        metadata.create_all(engine)

        with engine.begin() as database_connection:
            database_connection.execute(
                insert(repositories),
                [{"id": 1, "name": "repo-1"}],
            )

            database_connection.execute(
                insert(users),
                [{"id": 1, "username": "user-1"}],
            )

        extractor = BaseExtractor(
            connection=connection,
            tables=["repositories", "users"],
            batch_size=10,
        )

        result = extractor.extract(schema="main")

        assert result == {
            "repositories": [
                {"id": 1, "name": "repo-1"},
            ],
            "users": [
                {"id": 1, "username": "user-1"},
            ],
        }

    def test_returns_empty_dictionary_for_no_tables(
        self,
        connection,
    ):
        extractor = BaseExtractor(
            connection=connection,
            tables=[],
        )

        assert extractor.extract(schema="main") == {}


# ------------------------------------------------------------------
# Extraction validation
# ------------------------------------------------------------------


class TestExtractionValidation:
    """Tests for extract() argument validation."""

    @pytest.mark.parametrize(
        "schema",
        ["", "   ", None, 123],
    )
    def test_rejects_invalid_schema(
        self,
        extractor,
        schema,
    ):
        with pytest.raises(
            ValueError,
            match="schema must be a non-empty string",
        ):
            extractor.extract(schema=schema)

    @pytest.mark.parametrize(
        "batch_size",
        [0, -1, True, False, 1.5, "10"],
    )
    def test_rejects_invalid_runtime_batch_size(
        self,
        extractor,
        batch_size,
    ):
        with pytest.raises(
            ValueError,
            match="batch_size must be a positive integer",
        ):
            extractor.extract(
                schema="main",
                batch_size=batch_size,
            )


# ------------------------------------------------------------------
# Error handling
# ------------------------------------------------------------------


class TestExtractionErrorHandling:
    """Tests for database and extraction failures."""

    def test_propagates_missing_table_error(
        self,
        connection,
    ):
        extractor = BaseExtractor(
            connection=connection,
            tables=["missing_table"],
        )

        with pytest.raises(TableNotFoundError):
            extractor.extract(schema="main")

    def test_propagates_sqlalchemy_errors(
        self,
        extractor,
        monkeypatch,
    ):
        def raise_database_error(*args, **kwargs):
            raise SQLAlchemyError("Database failure")

        monkeypatch.setattr(
            extractor,
            "_extract_table",
            raise_database_error,
        )

        with pytest.raises(
            SQLAlchemyError,
            match="Database failure",
        ):
            extractor.extract(schema="main")


# ------------------------------------------------------------------
# Batch iteration and resource cleanup
# ------------------------------------------------------------------


class TestBatchIteration:
    """Tests for result fetching and cleanup."""

    def test_fetches_records_in_batches(self, extractor):
        table = extractor._get_table(
            schema="main",
            table_name="repositories",
        )

        with extractor._connection.engine.connect() as connection:
            batches = list(
                extractor._iter_batches(
                    connection=connection,
                    table=table,
                    batch_size=2,
                )
            )

        assert [len(batch) for batch in batches] == [2, 2, 1]

    def test_closes_result_after_fetching(self, extractor):
        table = extractor._get_table(
            schema="main",
            table_name="repositories",
        )
        result = MagicMock()
        result.mappings.return_value.fetchmany.side_effect = [
            [{"id": 1, "name": "repo-1"}],
            [],
        ]

        mock_connection = MagicMock()
        mock_connection.execution_options.return_value = (
            mock_connection
        )
        mock_connection.execute.return_value = result

        # table = MagicMock()

        batches = list(
            extractor._iter_batches(
                connection=mock_connection,
                table=table,
                batch_size=10,
            )
        )

        assert len(batches) == 1
        result.close.assert_called_once()

    def test_closes_result_when_fetching_fails(self, extractor):
        table = extractor._get_table(
            schema="main",
            table_name="repositories",
        )

        result = MagicMock()
        result.mappings.return_value.fetchmany.side_effect = (
            SQLAlchemyError("Fetch failure")
        )

        mock_connection = MagicMock()
        mock_connection.execution_options.return_value = (
            mock_connection
        )
        mock_connection.execute.return_value = result

        with pytest.raises(
            SQLAlchemyError,
            match="Fetch failure",
        ):
            list(
                extractor._iter_batches(
                    connection=mock_connection,
                    table=table,
                    batch_size=10,
                )
            )

        result.close.assert_called_once()


# ------------------------------------------------------------------
# Specialized extractors
# ------------------------------------------------------------------


class TestSpecializedExtractors:
    """Tests for repository and user extractors."""

    def test_repository_extractor_configuration(
        self,
        connection,
    ):
        extractor = RepositoryExtractor(
            connection=connection,
        )

        assert extractor.ENTITY_LABEL == "repository"

    def test_user_extractor_configuration(
        self,
        connection,
    ):
        extractor = UserExtractor(
            connection=connection,
        )

        assert extractor.ENTITY_LABEL == "user"

    def test_repository_extractor_accepts_custom_tables(
        self,
        connection,
    ):
        extractor = RepositoryExtractor(
            connection=connection,
            tables=["repositories"],
            batch_size=50,
        )

        assert extractor._tables == frozenset(
            {"repositories"}
        )
        assert extractor._batch_size == 50

    def test_user_extractor_accepts_custom_tables(
        self,
        connection,
    ):
        extractor = UserExtractor(
            connection=connection,
            tables=["users"],
            batch_size=25,
        )

        assert extractor._tables == frozenset({"users"})
        assert extractor._batch_size == 25
