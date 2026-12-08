# tests/unit/data/test_preprocessor.py

"""Unit test for the DataPreprocessor class."""

import logging
from unittest.mock import MagicMock

import pytest

from github_recommender.data.preprocessor import DataPreprocessor


@pytest.fixture
def repository_extractor() -> MagicMock:
    """Fixture for a mock RepositoryExtractor."""
    return MagicMock()

@pytest.fixture
def user_extractor() -> MagicMock:
    """Fixture for a mock UserExtractor."""
    return MagicMock()

@pytest.fixture
def preprocessor(
    user_extractor: MagicMock,
    repository_extractor: MagicMock,
) -> DataPreprocessor:
    """Fixture for the DataPreprocessor instance."""
    return DataPreprocessor(
        repository_extractor=repository_extractor,
        user_extractor=user_extractor,
    )

@pytest.fixture()
def repository_data():
    """Fixture for mock repository data."""
    return { 
        "repository": [
            {"id": 1, "name": "repo1"},
            {"id": 2, "name": "repo2"},
        ],
        "languages": [
            {"id": 1, "language": "Python"},
            {"id": 2, "language": "JavaScript"},
        ],
    }

@pytest.fixture()
def user_data():
    """Fixture for mock user data."""
    return {
        "user": [
            {"id": 1, "username": "user1"},
            {"id": 2, "username": "user2"},
        ],
        "followers": [
            {"id": 1, "follower_id": 2},
            {"id": 2, "follower_id": 1},
        ],
    }


class TestDataPreprocessorInit:
    """Unit tests for the DataPreprocessor class initialization."""

    def test_init_with_valid_extractors(
        self,
        repository_extractor: MagicMock,
        user_extractor: MagicMock,
    ) -> None:
        """Test that DataPreprocessor initializes correctly with valid extractors."""
        preprocessor = DataPreprocessor(
            repository_extractor=repository_extractor,
            user_extractor=user_extractor,
        )
        assert (
            preprocessor._repository_extractor is repository_extractor
        )
        
        assert (
            preprocessor._user_extractor is user_extractor
        )


class TestSchemaValidation:
    """Tests for production schema validation."""

    @pytest.mark.parametrize(
        "schema",
        [
            "",
            " ",
            "   ",
            "\t",
            "\n",
        ],
    )
    
    def test_rejects_empty_or_whitespace_schema(
        self,
        preprocessor,
        schema,
    ):
        with pytest.raises(
            ValueError,
            match="must be a non-empty string",
        ):
            preprocessor.preprocess_data(
                production_schema=schema,
            )

    @pytest.mark.parametrize(
        "schema",
        [
            " production",
            "production ",
            " production ",
            "\tproduction",
            "production\n",
        ],
    )
    def test_rejects_schema_with_surrounding_whitespace(
        self,
        preprocessor,
        schema,
    ):
        with pytest.raises(
            ValueError,
            match="must not contain",
        ):
            preprocessor.preprocess_data(
                production_schema=schema,
            )

    @pytest.mark.parametrize(
        "schema",
        [
            None,
            123,
            1.5,
            [],
            {},
            True,
        ],
    )
    def test_rejects_non_string_schema(
        self,
        preprocessor,
        schema,
    ):
        with pytest.raises(
            ValueError,
            match="must be a non-empty string",
        ):
            preprocessor.preprocess_data(
                production_schema=schema,
            )

    @pytest.mark.parametrize(
        "schema",
        [
            "production",
            "development",
            "staging",
            "test_schema",
            "schema_123",
        ],
    )
    def test_accepts_valid_schema_names(
        self,
        preprocessor,
        repository_extractor,
        user_extractor,
        schema,
    ):
        repository_extractor.extract.return_value = {}
        user_extractor.extract.return_value = {}

        result = preprocessor.preprocess_data(
            production_schema=schema,
        )

        assert result == {
            "repositories": {},
            "users": {},
        }

        repository_extractor.extract.assert_called_once_with(
            schema=schema,
        )
        user_extractor.extract.assert_called_once_with(
            schema=schema,
        )

    def test_invalid_schema_does_not_call_extractors(
        self,
        preprocessor,
        repository_extractor,
        user_extractor,
    ):
        with pytest.raises(ValueError):
            preprocessor.preprocess_data(
                production_schema=" invalid ",
            )

        repository_extractor.extract.assert_not_called()
        user_extractor.extract.assert_not_called()


class TestRecordCounting:
    """Tests for extracted record counting."""

    @pytest.mark.parametrize(
        ("data", "expected_count"),
        [
            ({}, 0),
            ({"repositories": []}, 0),
            ({"repositories": [{}]}, 1),
            (
                {
                    "repositories": [{}, {}],
                    "languages": [{}, {}],
                },
                4,
            ),
            (
                {
                    "repositories": [{}, {}, {}],
                    "languages": [{}, {}],
                    "topics": [{}],
                },
                6,
            ),
        ],
    )
    def test_count_records(
        self,
        data,
        expected_count,
    ):
        assert (
            DataPreprocessor._count_records(data)
            == expected_count
        )


class TestDataExtraction:
    """Tests for repository and user data extraction."""

    def test_extracts_repository_and_user_data(
        self,
        preprocessor,
        repository_extractor,
        user_extractor,
        repository_data,
        user_data,
    ):
        repository_extractor.extract.return_value = (
            repository_data
        )
        user_extractor.extract.return_value = user_data

        result = preprocessor.preprocess_data(
            production_schema="production",
        )

        assert result == {
            "repositories": repository_data,
            "users": user_data,
        }

    def test_uses_default_production_schema(
        self,
        preprocessor,
        repository_extractor,
        user_extractor,
    ):
        repository_extractor.extract.return_value = {}
        user_extractor.extract.return_value = {}

        preprocessor.preprocess_data()

        repository_extractor.extract.assert_called_once_with(
            schema="production",
        )
        user_extractor.extract.assert_called_once_with(
            schema="production",
        )

    def test_calls_repository_extractor_before_user_extractor(
        self,
        preprocessor,
        repository_extractor,
        user_extractor,
    ):
        repository_extractor.extract.return_value = {}
        user_extractor.extract.return_value = {}

        preprocessor.preprocess_data()

        assert repository_extractor.extract.call_count == 1
        assert user_extractor.extract.call_count == 1

    def test_preserves_extracted_data_without_modification(
        self,
        preprocessor,
        repository_extractor,
        user_extractor,
        repository_data,
        user_data,
    ):
        repository_extractor.extract.return_value = (
            repository_data
        )
        user_extractor.extract.return_value = user_data

        result = preprocessor.preprocess_data()

        assert result["repositories"] is repository_data
        assert result["users"] is user_data

    def test_handles_empty_extraction_results(
        self,
        preprocessor,
        repository_extractor,
        user_extractor,
    ):
        repository_extractor.extract.return_value = {}
        user_extractor.extract.return_value = {}

        result = preprocessor.preprocess_data()

        assert result == {
            "repositories": {},
            "users": {},
        }

    def test_handles_multiple_tables_with_empty_records(
        self,
        preprocessor,
        repository_extractor,
        user_extractor,
    ):
        repository_extractor.extract.return_value = {
            "repositories": [],
            "languages": [],
        }
        user_extractor.extract.return_value = {
            "users": [],
            "profiles": [],
        }

        result = preprocessor.preprocess_data()

        assert result == {
            "repositories": {
                "repositories": [],
                "languages": [],
            },
            "users": {
                "users": [],
                "profiles": [],
            },
        }


class TestExtractionFailures:
    """Tests for extraction errors and exception propagation."""

    def test_propagates_repository_extraction_error(
        self,
        preprocessor,
        repository_extractor,
        user_extractor,
        caplog,
    ):
        error = RuntimeError(
            "Repository extraction failed."
        )
        repository_extractor.extract.side_effect = error

        with caplog.at_level(logging.ERROR):
            with pytest.raises(RuntimeError) as exc_info:
                preprocessor.preprocess_data()

        assert exc_info.value is error

        repository_extractor.extract.assert_called_once_with(
            schema="production",
        )
        user_extractor.extract.assert_not_called()

        assert (
            "Production data extraction failed"
            in caplog.text
        )

    def test_propagates_user_extraction_error(
        self,
        preprocessor,
        repository_extractor,
        user_extractor,
        caplog,
    ):
        repository_extractor.extract.return_value = {
            "repositories": [{}],
        }

        error = RuntimeError(
            "User extraction failed."
        )
        user_extractor.extract.side_effect = error

        with caplog.at_level(logging.ERROR):
            with pytest.raises(RuntimeError) as exc_info:
                preprocessor.preprocess_data()

        assert exc_info.value is error

        repository_extractor.extract.assert_called_once_with(
            schema="production",
        )
        user_extractor.extract.assert_called_once_with(
            schema="production",
        )

        assert (
            "Production data extraction failed"
            in caplog.text
        )

    def test_propagates_value_error_from_extractor(
        self,
        preprocessor,
        repository_extractor,
        user_extractor,
    ):
        repository_extractor.extract.side_effect = ValueError(
            "Invalid repository data."
        )

        with pytest.raises(
            ValueError,
            match="Invalid repository data",
        ):
            preprocessor.preprocess_data()

        user_extractor.extract.assert_not_called()

    def test_propagates_keyboard_interrupt(
        self,
        preprocessor,
        repository_extractor,
    ):
        repository_extractor.extract.side_effect = (
            KeyboardInterrupt
        )

        with pytest.raises(KeyboardInterrupt):
            preprocessor.preprocess_data()


class TestLogging:
    """Tests for preprocessing log messages."""

    def test_logs_preprocessing_start_and_completion(
        self,
        preprocessor,
        repository_extractor,
        user_extractor,
        caplog,
    ):
        repository_extractor.extract.return_value = {}
        user_extractor.extract.return_value = {}

        with caplog.at_level(logging.INFO):
            preprocessor.preprocess_data()

        assert (
            "Starting production data preprocessing."
            in caplog.text
        )
        assert (
            "Production data preprocessing completed successfully."
            in caplog.text
        )

    def test_logs_extracted_record_counts(
        self,
        preprocessor,
        repository_extractor,
        user_extractor,
        repository_data,
        user_data,
        caplog,
    ):
        repository_extractor.extract.return_value = (
            repository_data
        )
        user_extractor.extract.return_value = user_data

        with caplog.at_level(logging.INFO):
            preprocessor.preprocess_data(
                production_schema="production",
            )

        assert (
            "Extracted 4 repository records and 4 user records"
            in caplog.text
        )
        assert "production" in caplog.text

    def test_does_not_log_success_after_extraction_failure(
        self,
        preprocessor,
        repository_extractor,
        caplog,
    ):
        repository_extractor.extract.side_effect = RuntimeError(
            "Extraction failed."
        )

        with caplog.at_level(logging.INFO):
            with pytest.raises(RuntimeError):
                preprocessor.preprocess_data()

        assert (
            "Production data preprocessing completed successfully."
            not in caplog.text
        )

    def test_logs_custom_schema_name(
        self,
        preprocessor,
        repository_extractor,
        user_extractor,
        caplog,
    ):
        repository_extractor.extract.return_value = {}
        user_extractor.extract.return_value = {}

        with caplog.at_level(logging.INFO):
            preprocessor.preprocess_data(
                production_schema="staging",
            )

        assert (
            "Extracting repository and user data from 'staging'."
            in caplog.text
        )