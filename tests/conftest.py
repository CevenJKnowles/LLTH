"""Shared fixtures for the tests."""

import pytest

from llth import settings


@pytest.fixture(autouse=True)
def temporary_settings(tmp_path, monkeypatch):
    """Point the settings folder at a temporary one, so no test touches real settings."""
    monkeypatch.setattr(settings, "SETTINGS_DIR", tmp_path)
