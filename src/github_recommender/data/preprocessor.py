# src/github_recommender/data/preprocessor.py

"""
Data preprocessing orchestration for GitHub repository and user data.

Coordinates data extraction from the production database and
organizes the extracted records for downstream training guardrails.
"""

from __future__ import annotations

import logging
from typing import Any, TypeAlias

from github_recommender.data.extractor import (
    RepositoryExtractor,
    UserExtractor,
)


logger = logging.getLogger(__name__)


Record: TypeAlias = dict[str, Any]
ExtractedData: TypeAlias = dict[str, list[Record]]

PreprocessingResult: TypeAlias = dict[str, ExtractedData]


class DataPreprocessor:
    """Coordinate extraction and organization of production data."""

    def __init__(
        self,
        repository_extractor: RepositoryExtractor,
        user_extractor: UserExtractor,
    ) -> None:
        """Initialize the data preprocessor.

        Args:
            repository_extractor: Extracts repository records.
            user_extractor: Extracts user records.
        """
        self._repository_extractor = repository_extractor
        self._user_extractor = user_extractor

    @staticmethod
    def _validate_schema(
        schema: str,
        parameter_name: str,
    ) -> None:
        """Validate the production database schema name.

        Args:
            schema: Database schema name.
            parameter_name: Name of the parameter being validated.

        Raises:
            ValueError: If the schema name is empty or contains
                leading or trailing whitespace.
        """
        if not isinstance(schema, str) or not schema.strip():
            raise ValueError(
                f"{parameter_name} must be a non-empty string."
            )

        if schema != schema.strip():
            raise ValueError(
                f"{parameter_name} must not contain "
                "leading or trailing whitespace."
            )

    @staticmethod
    def _count_records(data: ExtractedData) -> int:
        """Count records across all extracted tables."""
        return sum(
            len(records)
            for records in data.values()
        )

    def _extract(
        self,
        schema: str,
    ) -> PreprocessingResult:
        """Extract repository and user data from a schema.

        Args:
            schema: Production database schema name.

        Returns:
            Extracted repository and user data.
        """
        logger.info(
            "Extracting repository and user data from '%s'.",
            schema,
        )

        repository_data = self._repository_extractor.extract(
            schema=schema,
        )

        user_data = self._user_extractor.extract(
            schema=schema,
        )

        logger.info(
            "Extracted %d repository records and %d user records "
            "from '%s'.",
            self._count_records(repository_data),
            self._count_records(user_data),
            schema,
        )

        return {
            "repositories": repository_data,
            "users": user_data,
        }

    def preprocess_data(
        self,
        production_schema: str = "production",
    ) -> PreprocessingResult:
        """Extract and organize production data.

        Args:
            production_schema: Database schema containing
                production repository and user records.

        Returns:
            Extracted repository and user data organized by
            entity type.

        Raises:
            ValueError: If the production schema name is invalid.
            Exception: If data extraction fails.
        """
        self._validate_schema(
            production_schema,
            "production_schema",
        )

        logger.info(
            "Starting production data preprocessing."
        )

        try:
            result = self._extract(
                production_schema,
            )

        except Exception:
            logger.exception(
                "Production data extraction failed for schema '%s'.",
                production_schema,
            )
            raise

        logger.info(
            "Production data preprocessing completed successfully."
        )

        return result
