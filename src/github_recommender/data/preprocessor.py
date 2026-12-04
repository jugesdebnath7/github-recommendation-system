# src/github_recommender/data/preprocessor.py


"""
Preprocessing orchestration for GitHub repository and user data.

Coordinates extraction, validation, cleaning, and normalization
before passing data to the feature engineering stage.
"""

from __future__ import annotations

import logging
from typing import Any, TypeAlias

from github_recommender.data.extractor import (
    RepositoryExtractor,
    UserExtractor,
)
from github_recommender.data.validator import DataValidator
from github_recommender.data.cleaner import DataCleaner
from github_recommender.data.normalizer import DataNormalizer


logger = logging.getLogger(__name__)


Record: TypeAlias = dict[str, Any]
ExtractedData: TypeAlias = dict[str, list[Record]]

SchemaData: TypeAlias = dict[str, ExtractedData]
PreprocessingResult: TypeAlias = dict[str, SchemaData]


class DataPreprocessor:
    """Coordinate data extraction and preprocessing."""

    def __init__(
        self,
        repository_extractor: RepositoryExtractor,
        user_extractor: UserExtractor,
    ) -> None:
        self._repository_extractor = repository_extractor
        self._user_extractor = user_extractor

        # Reusable, stateless processing components.
        self._validator = DataValidator()
        self._cleaner = DataCleaner()
        self._normalizer = DataNormalizer()

    @staticmethod
    def _validate_schema(schema: str, parameter_name: str) -> None:
        """Validate a database schema name."""
        if not isinstance(schema, str) or not schema.strip():
            raise ValueError(
                f"{parameter_name} must be a non-empty string."
            )

    @staticmethod
    def _count_records(data: ExtractedData) -> int:
        """Count records across all extracted tables."""
        return sum(len(records) for records in data.values())

    def _extract(
        self,
        schema: str,
    ) -> tuple[ExtractedData, ExtractedData]:
        """Extract repository and user records from a schema."""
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

        return repository_data, user_data

    def _preprocess_schema(self, schema: str) -> SchemaData:
        """Run the complete preprocessing workflow for one schema."""

        # 1. Extract
        repository_data, user_data = self._extract(schema)

        # 2. Validate
        logger.info("Validating data from '%s'.", schema)

        self._validator.validate(
            repository_data,
            user_data,
        )

        # 3. Clean
        logger.info("Cleaning data from '%s'.", schema)

        repository_data, user_data = self._cleaner.clean(
            repository_data,
            user_data,
        )

        # 4. Normalize
        logger.info("Normalizing data from '%s'.", schema)

        repository_data, user_data = self._normalizer.normalize(
            repository_data,
            user_data,
        )

        logger.info(
            "Preprocessing completed for '%s'. "
            "Repositories: %d. Users: %d.",
            schema,
            self._count_records(repository_data),
            self._count_records(user_data),
        )

        return {
            "repositories": repository_data,
            "users": user_data,
        }

    def preprocess_data(
        self,
        staging_schema: str = "staging",
        curated_schema: str = "curated",
    ) -> PreprocessingResult:
        """Extract and preprocess repository and user data.

        Each schema is processed independently.

        Args:
            staging_schema: Schema containing staging records.
            curated_schema: Schema containing curated records.

        Returns:
            Processed repository and user data organized by schema.

        Raises:
            ValueError: If either schema name is invalid.
            Exception: If extraction or preprocessing fails.
        """
        self._validate_schema(staging_schema, "staging_schema")
        self._validate_schema(curated_schema, "curated_schema")

        logger.info("Starting data preprocessing.")

        try:
            results: PreprocessingResult = {}

            results["staging"] = self._preprocess_schema(
                staging_schema,
            )

            results["curated"] = self._preprocess_schema(
                curated_schema,
            )

        except Exception:
            logger.exception(
                "Data preprocessing failed for schemas '%s' and '%s'.",
                staging_schema,
                curated_schema,
            )
            raise

        logger.info("Data preprocessing completed successfully.")

        return results
