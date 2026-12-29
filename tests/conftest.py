"""Shared fixtures for the tests."""

import pytest

from llth import __main__ as main_module
from llth import app as app_module
from llth import experts, settings


@pytest.fixture(autouse=True)
def temporary_settings(tmp_path, monkeypatch):
    """Point the user's folders at temporary ones, so no test touches real files."""
    monkeypatch.setattr(settings, "SETTINGS_DIR", tmp_path)
    monkeypatch.setattr(experts, "USER_EXPERTS_DIR", tmp_path / "user-experts")
    monkeypatch.setattr(main_module, "DATA_ROOT", tmp_path / "data-root")
    monkeypatch.setattr(app_module, "DATA_ROOT", tmp_path / "data-root")
