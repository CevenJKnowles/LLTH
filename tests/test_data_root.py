"""Tests for creating the data folder."""

import pytest

from llth import experts, servers, settings
from llth.data_root import create_missing

# The tree of ADR-007 §2, stated here so that a lost folder is noticed
TREE = [
    "LLTH/experts",
    "LLTH/memory",
    "LLTH/sessions",
    "LLTH/handoffs",
    "LLTH/settings",
    "LLTH/run",
    "LLTH/trash",
    "LLTH/logs",
    "user/preferences/templates",
    "user/projects",
    "user/code",
    "user/documents/originals",
    "user/documents/converted",
    "user/documents/outputs",
]


@pytest.fixture
def root(tmp_path, monkeypatch):
    """A fresh data folder that the settings are read from."""
    path = tmp_path / "data"
    monkeypatch.setattr(settings, "SETTINGS_DIR", path / "LLTH" / "settings")
    monkeypatch.setattr(servers, "SETTINGS_DIR", path / "LLTH" / "settings")
    return path


def test_a_fresh_folder_has_all_that_llth_needs_to_start(root):
    create_missing(root)
    assert [folder for folder in TREE if not (root / folder).is_dir()] == []
    assert settings.load_app_settings().spelling == "british"
    server_keys = servers.load_server_settings().servers
    loaded = experts.load_experts()
    assert next(iter(loaded)) == "default"
    assert all(expert.server in server_keys for expert in loaded.values())


def test_the_new_files_are_named(root):
    assert create_missing(root) == [
        "user/preferences/about-me.md",
        "user/preferences/style.md",
        "user/preferences/defaults.md",
        "LLTH/settings/app.json",
        "LLTH/settings/servers.json",
    ]


def test_existing_files_are_never_changed(root):
    create_missing(root)
    (root / "user/preferences/style.md").write_text("Mine.", encoding="utf-8")
    (root / "LLTH/settings/app.json").write_text("{}", encoding="utf-8")
    assert create_missing(root) == []
    assert (root / "user/preferences/style.md").read_text("utf-8") == "Mine."
    assert (root / "LLTH/settings/app.json").read_text("utf-8") == "{}"


def test_only_a_missing_file_is_recreated(root):
    create_missing(root)
    (root / "LLTH/settings/app.json").unlink()
    assert create_missing(root) == ["LLTH/settings/app.json"]
