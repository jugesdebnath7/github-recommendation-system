# src/github_recommender/data/extractor.py

"""
Database extractors for GitHub repository and user data.

Provides shared, schema-aware extraction using SQLAlchemy Core.
RepositoryExtractor and UserExtractor configure the default tables
for their respective entities.
"""

from __future__ import annotations

import logging
from collections.abc import Iterable, Iterator
from typing import Any, TypeAlias

from sqlalchemy import Connection, MetaData, Table, inspect, select
from sqlalchemy.exc import NoSuchTableError, SQLAlchemyError

from github_recommender.core.constants import (
    REPOSITORY_MODEL,
    USER_MODEL,
)
from github_recommender.core.exceptions import TableNotFoundError
from github_recommender.database.connection import DatabaseConnection


logger = logging.getLogger(__name__)

DEFAULT_BATCH_SIZE = 1_000

Record: TypeAlias = dict[str, Any]
ExtractedData: TypeAlias = dict[str, list[Record]]


class BaseExtractor:
    """Base class for schema-aware database extraction."""

    ENTITY_LABEL = "entity"

    def __init__(
        self,
        connection: DatabaseConnection,
        tables: Iterable[str],
        batch_size: int = DEFAULT_BATCH_SIZE,
    ) -> None:
        self._validate_batch_size(batch_size)

        configured_tables = frozenset(tables)

        if any(
            not isinstance(table, str) or not table.strip()
            for table in configured_tables
        ):
            raise ValueError(
                "Table names must be non-empty strings."
            )

        self._connection = connection
        self._metadata = MetaData()
        self._tables = configured_tables
        self._batch_size = batch_size

    @staticmethod
    def _validate_batch_size(batch_size: int) -> None:
        """Validate a batch size."""
        if (
            isinstance(batch_size, bool)
            or not isinstance(batch_size, int)
            or batch_size <= 0
        ):
            raise ValueError(
                "batch_size must be a positive integer."
            )

    def _get_table(
        self,
        schema: str,
        table_name: str,
    ) -> Table:
        """Reflect a table from the specified schema."""
        engine = self._connection.engine

        if not inspect(engine).has_table(
            table_name,
            schema=schema,
        ):
            raise TableNotFoundError(
                f"Table '{table_name}' does not exist "
                f"in schema '{schema}'.",
                details={
                    "table_name": table_name,
                    "schema": schema,
                },
            )

        try:
            return Table(
                table_name,
                self._metadata,
                schema=schema,
                autoload_with=engine,
                extend_existing=True,
            )
        except NoSuchTableError as exc:
            raise TableNotFoundError(
                f"Table '{table_name}' does not exist "
                f"in schema '{schema}'.",
                details={
                    "table_name": table_name,
                    "schema": schema,
                },
            ) from exc

    def _iter_batches(
        self,
        connection: Connection,
        table: Table,
        batch_size: int,
    ) -> Iterator[list[Record]]:
        """Yield records in batches from a database table."""
        query = select(table)

        result = connection.execution_options(
            stream_results=True,
            max_row_buffer=batch_size,
        ).execute(query)

        try:
            mappings = result.mappings()

            while batch := mappings.fetchmany(batch_size):
                yield [dict(row) for row in batch]

        finally:
            result.close()

    def _extract_table(
        self,
        connection: Connection,
        schema: str,
        table_name: str,
        batch_size: int,
    ) -> list[Record]:
        """Extract all records from a single table."""
        table = self._get_table(schema, table_name)

        records: list[Record] = []
        batch_count = 0

        for batch in self._iter_batches(
            connection,
            table,
            batch_size,
        ):
            records.extend(batch)
            batch_count += 1

        logger.info(
            "Extracted %d %s records from '%s.%s' "
            "in %d batches.",
            len(records),
            self.ENTITY_LABEL,
            schema,
            table_name,
            batch_count,
        )

        return records

    def extract(
        self,
        schema: str,
        batch_size: int | None = None,
    ) -> ExtractedData:
        """Extract records from all configured tables.

        Records are fetched incrementally but accumulated in memory
        to preserve the dictionary-based return interface.

        Args:
            schema: Database schema containing the configured tables.
            batch_size: Maximum number of records fetched per batch.
                Defaults to the instance batch size.

        Returns:
            Dictionary mapping table names to extracted records.

        Raises:
            ValueError: If the schema or batch size is invalid.
            TableNotFoundError: If a configured table is missing.
            SQLAlchemyError: If a database operation fails.
        """
        if not isinstance(schema, str) or not schema.strip():
            raise ValueError(
                "schema must be a non-empty string."
            )

        effective_batch_size = (
            self._batch_size
            if batch_size is None
            else batch_size
        )
        self._validate_batch_size(effective_batch_size)

        extracted_data: ExtractedData = {}

        logger.info(
            "Starting %s extraction from schema '%s'.",
            self.ENTITY_LABEL,
            schema,
        )

        try:
            with self._connection.engine.connect() as connection:
                for table_name in sorted(self._tables):
                    extracted_data[table_name] = (
                        self._extract_table(
                            connection=connection,
                            schema=schema,
                            table_name=table_name,
                            batch_size=effective_batch_size,
                        )
                    )

        except TableNotFoundError:
            logger.exception(
                "Missing table during %s extraction "
                "from schema '%s'.",
                self.ENTITY_LABEL,
                schema,
            )
            raise

        except SQLAlchemyError:
            logger.exception(
                "Database error during %s extraction "
                "from schema '%s'.",
                self.ENTITY_LABEL,
                schema,
            )
            raise

        logger.info(
            "Completed %s extraction from schema '%s'. "
            "Successfully extracted %d tables.",
            self.ENTITY_LABEL,
            schema,
            len(extracted_data),
        )

        return extracted_data


class RepositoryExtractor(BaseExtractor):
    """Extract repository-related database records."""

    ENTITY_LABEL = "repository"

    def __init__(
        self,
        connection: DatabaseConnection,
        tables: Iterable[str] = REPOSITORY_MODEL,
        batch_size: int = DEFAULT_BATCH_SIZE,
    ) -> None:
        super().__init__(
            connection=connection,
            tables=tables,
            batch_size=batch_size,
        )


class UserExtractor(BaseExtractor):
    """Extract user-related database records."""

    ENTITY_LABEL = "user"

    def __init__(
        self,
        connection: DatabaseConnection,
        tables: Iterable[str] = USER_MODEL,
        batch_size: int = DEFAULT_BATCH_SIZE,
    ) -> None:
        super().__init__(
            connection=connection,
            tables=tables,
            batch_size=batch_size,
        )
