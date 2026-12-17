"""Smoke tests that do not require a live database."""

from app.core.config import Settings
from app.main import create_app


def test_create_app_has_health_route() -> None:
    app = create_app()
    paths = {route.path for route in app.routes}
    assert "/health" in paths
    assert "/docs" in paths


def test_settings_defaults() -> None:
    settings = Settings(
        _env_file=None,  # type: ignore[call-arg]
        database_url="postgresql+asyncpg://zakati:zakati@localhost:5432/zakati",
        database_url_sync="postgresql://zakati:zakati@localhost:5432/zakati",
    )
    assert settings.app_name == "Zakati"
    assert settings.zakati_default_country == "tn"
    assert "http://localhost:5173" in settings.cors_origin_list
