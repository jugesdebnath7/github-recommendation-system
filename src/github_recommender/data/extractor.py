# src/github_recommender/data/extractor.py

from __future__ import annotations

import logging
from typing import Any

from sqlalchemy import MetaData, Table, inspect, select

from github_recommender.database.connection import DatabaseConnection
from github_recommender.core.constants import (
    REPOSITORY_MODEL,
    USER_MODEL,
)
from github_recommender.core.exceptions import TableNotFoundError


logger = logging.getLogger(__name__)


class BaseExtractor:
    """Base class for database extraction."""

    def __init__(self, connection: DatabaseConnection) -> None:
        self._connection = connection
        self._metadata = MetaData()

    def _get_table(self, schema: str, table_name: str) -> Table:
        """Retrieve a SQLAlchemy Table object from a specific schema."""

        inspector = inspect(self._connection.engine)

        if not inspector.has_table(table_name, schema=schema):
            raise TableNotFoundError(
                f"Table '{table_name}' does not exist "
                f"in schema '{schema}'.",
                details={
                    "table_name": table_name,
                    "schema": schema,
                },
            )

        return Table(
            table_name,
            self._metadata,
            schema=schema,
            autoload_with=self._connection.engine,
            extend_existing=True,
        )

    def extract_table(
        self,
        schema: str,
        table_name: str,
    ) -> list[dict[str, Any]]:
        """Extract all records from a specified schema and table."""

        table = self._get_table(schema, table_name)
        query = select(table)

        try:
            with self._connection.engine.connect() as connection:
                result = connection.execute(query)
                records = [
                    dict(row)
                    for row in result.mappings()
                ]

        except Exception:
            logger.exception(
                "Failed to extract records from '%s.%s'.",
                schema,
                table_name,
            )
            raise

        logger.info(
            "Extracted %d records from '%s.%s'.",
            len(records),
            schema,
            table_name,
        )

        return records


class RepositoryExtractor(BaseExtractor):
    """Extract repository-related data."""

    def extract_repository_tables(
        self,
        schema: str,
    ) -> dict[str, list[dict[str, Any]]]:
        """Extract repository-related tables from a schema."""

        data: dict[str, list[dict[str, Any]]] = {}

        for table_name in sorted(REPOSITORY_MODEL):
            try:
                data[table_name] = self.extract_table(
                    schema,
                    table_name,
                )

            except TableNotFoundError as exc:
                logger.warning(
                    "Skipping repository table '%s.%s': %s",
                    schema,
                    table_name,
                    exc,
                )

        return data


class UserExtractor(BaseExtractor):
    """Extract user-related data."""

    def extract_user_tables(
        self,
        schema: str,
    ) -> dict[str, list[dict[str, Any]]]:
        """Extract user-related tables from a schema."""

        data: dict[str, list[dict[str, Any]]] = {}

        for table_name in sorted(USER_MODEL):
            try:
                data[table_name] = self.extract_table(
                    schema,
                    table_name,
                )

            except TableNotFoundError as exc:
                logger.warning(
                    "Skipping user table '%s.%s': %s",
                    schema,
                    table_name,
                    exc,
                )

        return data
