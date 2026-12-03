# tests/unit/config/test_settings.py


import pytest

from pydantic import ValidationError

from github_recommender.config.settings import (
    DatabaseSettings,
    Settings,
    get_settings,
    clear_settings_cache,
)


VALID_DATABASE_URL = (
    "postgresql://test_user:test_password@localhost:5432/test_db"
)


@pytest.fixture(autouse=True)
def reset_settings_cache():
    """Ensure every test starts with a clean settings cache."""
    clear_settings_cache()
    yield
    clear_settings_cache()


# --------------------------------------------------
# DatabaseSettings tests
# --------------------------------------------------


class TestDatabaseSettings:

    def test_valid_database_url(self):
        settings = DatabaseSettings(url=VALID_DATABASE_URL)

        assert settings.dsn.startswith("postgresql://")
        assert "localhost" in settings.dsn

    def test_default_pool_settings(self):
        settings = DatabaseSettings(url=VALID_DATABASE_URL)

        assert settings.pool_size == 5
        assert settings.pool_timeout == 30.0
        assert settings.max_overflow == 10
        assert settings.pool_recycle == 1800

    def test_custom_pool_settings(self):
        settings = DatabaseSettings(
            url=VALID_DATABASE_URL,
            pool_size=10,
            pool_timeout=60,
            max_overflow=20,
            pool_recycle=3600,
        )

        assert settings.pool_size == 10
        assert settings.pool_timeout == 60
        assert settings.max_overflow == 20
        assert settings.pool_recycle == 3600

    @pytest.mark.parametrize(
        "field,value",
        [
            ("pool_size", 0),
            ("pool_size", -1),
            ("pool_timeout", 0),
            ("pool_timeout", -1),
            ("max_overflow", -1),
            ("pool_recycle", 0),
            ("pool_recycle", -1),
        ],
    )
    def test_invalid_pool_settings(self, field, value):
        with pytest.raises(ValidationError):
            DatabaseSettings(
                url=VALID_DATABASE_URL,
                **{field: value},
            )

    def test_invalid_database_url(self):
        with pytest.raises(ValidationError):
            DatabaseSettings(url="not-a-valid-database-url")

    def test_database_settings_are_immutable(self):
        settings = DatabaseSettings(url=VALID_DATABASE_URL)

        with pytest.raises(ValidationError):
            settings.pool_size = 10


# --------------------------------------------------
# Settings tests
# --------------------------------------------------


class TestSettings:

    def test_default_application_settings(self):
        settings = Settings(
            database={"url": VALID_DATABASE_URL},
            _env_file=None,
        )

        assert settings.env == "development"
        assert settings.log_level == "INFO"

    def test_database_is_required(self):
        with pytest.raises(ValidationError):
            Settings(_env_file=None)

    @pytest.mark.parametrize(
        "environment",
        ["development", "staging", "production"],
    )
    def test_valid_environment(self, environment):
        settings = Settings(
            env=environment,
            database={"url": VALID_DATABASE_URL},
            _env_file=None,
        )

        assert settings.env == environment

    def test_invalid_environment(self):
        with pytest.raises(ValidationError):
            Settings(
                env="testing",
                database={"url": VALID_DATABASE_URL},
                _env_file=None,
            )

    @pytest.mark.parametrize(
        "level",
        ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"],
    )
    def test_valid_log_levels(self, level):
        settings = Settings(
            log_level=level,
            database={"url": VALID_DATABASE_URL},
            _env_file=None,
        )

        assert settings.log_level == level

    def test_invalid_log_level(self):
        with pytest.raises(ValidationError):
            Settings(
                log_level="TRACE",
                database={"url": VALID_DATABASE_URL},
                _env_file=None,
            )

    def test_settings_are_immutable(self):
        settings = Settings(
            database={"url": VALID_DATABASE_URL},
            _env_file=None,
        )

        with pytest.raises(ValidationError):
            settings.env = "production"


# --------------------------------------------------
# Environment variable tests
# --------------------------------------------------


class TestEnvironmentVariables:

    def test_load_application_environment(self, monkeypatch):
        monkeypatch.setenv("ENV", "production")
        monkeypatch.setenv("LOG_LEVEL", "WARNING")
        monkeypatch.setenv(
            "DATABASE__URL",
            VALID_DATABASE_URL,
        )

        settings = Settings(_env_file=None)

        assert settings.env == "production"
        assert settings.log_level == "WARNING"

    def test_load_nested_database_settings(self, monkeypatch):
        monkeypatch.setenv(
            "DATABASE__URL",
            VALID_DATABASE_URL,
        )
        monkeypatch.setenv("DATABASE__POOL_SIZE", "15")
        monkeypatch.setenv("DATABASE__MAX_OVERFLOW", "25")
        monkeypatch.setenv("DATABASE__POOL_TIMEOUT", "45.5")

        settings = Settings(_env_file=None)

        assert settings.database.pool_size == 15
        assert settings.database.max_overflow == 25
        assert settings.database.pool_timeout == 45.5

    def test_invalid_environment_variable(self, monkeypatch):
        monkeypatch.setenv("ENV", "invalid")
        monkeypatch.setenv(
            "DATABASE__URL",
            VALID_DATABASE_URL,
        )

        with pytest.raises(ValidationError):
            Settings(_env_file=None)


# --------------------------------------------------
# Settings cache tests
# --------------------------------------------------



class TestSettingsCache:

    def test_get_settings_returns_settings_instance(self, monkeypatch):
        monkeypatch.setenv(
            "DATABASE__URL",
            VALID_DATABASE_URL,
        )

        settings = get_settings()

        assert isinstance(settings, Settings)

    def test_get_settings_returns_cached_instance(self, monkeypatch):
        monkeypatch.setenv(
            "DATABASE__URL",
            VALID_DATABASE_URL,
        )

        first = get_settings()
        second = get_settings()

        assert first is second

    def test_clear_cache_reloads_settings(self, monkeypatch):
        monkeypatch.setenv("ENV", "development")
        monkeypatch.setenv(
            "DATABASE__URL",
            VALID_DATABASE_URL,
        )

        first = get_settings()

        monkeypatch.setenv("ENV", "production")

        assert get_settings().env == "development"

        clear_settings_cache()

        second = get_settings()

        assert second.env == "production"
        assert first is not second

    def test_missing_database_url_from_environment(self, monkeypatch):
        monkeypatch.delenv("DATABASE__URL", raising=False)

        with pytest.raises(ValidationError):
            Settings(_env_file=None)

    def test_nested_database_settings_are_immutable(self):
        settings = Settings(
            database={"url": VALID_DATABASE_URL},
            _env_file=None,
        )

        with pytest.raises(ValidationError):
            settings.database.pool_size = 20

    def test_unknown_settings_are_ignored(self, monkeypatch):
        monkeypatch.setenv("UNKNOWN_SETTING", "some-value")
        monkeypatch.setenv(
            "DATABASE__URL",
            VALID_DATABASE_URL,
        )

        settings = Settings(_env_file=None)

        assert settings.env == "development"
