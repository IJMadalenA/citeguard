"""Database URL parsing tests (pure, no DB connection)."""

from citeguard.config import settings as settings_module


def database_config(url: str) -> dict[str, object]:
    config = getattr(settings_module, "database_config", None)
    assert callable(config), "citeguard.config.settings.database_config is required"
    return config(url)


def test_database_config_decodes_reserved_characters_in_credentials_and_name() -> None:
    # R3: USER, PASSWORD and NAME are percent-decoded before reaching Django.
    config = database_config("postgres://user%40x:p%40ss@localhost:5432/db%2Fname")
    assert config["USER"] == "user@x"
    assert config["PASSWORD"] == "p@ss"
    assert config["NAME"] == "db/name"
    assert config["PORT"] == 5432
    assert config["OPTIONS"] == {}
