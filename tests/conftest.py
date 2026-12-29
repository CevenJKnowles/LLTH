"""Shared fixtures for the tests."""

import pytest

from llth import experts, settings


@pytest.fixture(autouse=True)
def temporary_settings(tmp_path, monkeypatch):
    """Point the user's folders at temporary ones, so no test touches real files."""
    monkeypatch.setattr(settings, "SETTINGS_DIR", tmp_path)
    monkeypatch.setattr(experts, "USER_EXPERTS_DIR", tmp_path / "user-experts")
