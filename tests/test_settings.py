"""Tests for the strict reader and for the app and state settings."""

import json

import pytest

from llth import settings
from llth.settings import (
    Accessibility,
    AppSettings,
    AppState,
    ConfirmReach,
    Each,
    SettingsError,
    load_app_settings,
    load_state,
    read_strict,
    save_state,
)

SCHEMA = {
    "port": int,
    "mode": ("fast", "best"),
    "nested": {"flag": bool},
    "names": [str],
    "servers": Each({"label": str}),
    "note": str | None,
}
VALID = {
    "version": 1,
    "port": 8765,
    "mode": "best",
    "nested": {"flag": True},
    "names": ["a", "b"],
    "servers": {"S1": {"label": "First"}},
    "note": None,
}
APP = {
    "version": 1,
    "port": 8765,
    "ocr_model": "best",
    "spelling": "british",
    "confirm_reach": {"memory": "new", "documents": "change"},
}


@pytest.fixture
def folder(tmp_path, monkeypatch):
    """An empty settings folder, in place of the real one."""
    monkeypatch.setattr(settings, "SETTINGS_DIR", tmp_path)
    return tmp_path


def write(folder, name, data):
    (folder / name).write_text(json.dumps(data), encoding="utf-8")


def test_a_valid_file_is_returned(folder):
    write(folder, "data.json", VALID)
    data = read_strict(folder / "data.json", SCHEMA)
    assert data == {k: v for k, v in VALID.items() if k != "version"}


def test_a_missing_file_names_the_file_and_the_folder(folder):
    with pytest.raises(SettingsError, match=r"data\.json: file not found in .*"):
        read_strict(folder / "data.json", SCHEMA)


def test_broken_json_names_the_file(folder):
    (folder / "data.json").write_text("{not json", encoding="utf-8")
    with pytest.raises(SettingsError, match=r"data\.json: "):
        read_strict(folder / "data.json", SCHEMA)


def test_a_file_that_is_not_an_object_is_refused(folder):
    write(folder, "data.json", [])
    with pytest.raises(SettingsError, match=r"data\.json: must be a JSON object"):
        read_strict(folder / "data.json", SCHEMA)


@pytest.mark.parametrize(
    ("changes", "pattern"),
    [
        ({"version": 2}, r"version: must be 1 \(found 2\)"),
        ({"version": True}, r"version: must be 1"),
        ({"port": "8765"}, r"port: must be int \(found str\)"),
        ({"port": True}, r"port: must be int \(found bool\)"),
        ({"mode": "slow"}, r"mode: must be one of fast, best \(found 'slow'\)"),
        ({"nested": {"flag": "yes"}}, r"nested\.flag: must be bool"),
        ({"nested": []}, r"nested: must be a JSON object"),
        ({"names": [1]}, r"names\[0\]: must be str"),
        ({"names": "a"}, r"names: must be a list"),
        ({"servers": {"S1": {"label": 5}}}, r"servers\.S1\.label: must be str"),
        ({"note": 5}, r"note: must be str \| None"),
        ({"colour": "red"}, r"colour: unknown key"),
    ],
)
def test_a_wrong_value_names_the_file_and_the_key(folder, changes, pattern):
    write(folder, "data.json", {**VALID, **changes})
    with pytest.raises(SettingsError, match=rf"data\.json: {pattern}"):
        read_strict(folder / "data.json", SCHEMA)


@pytest.mark.parametrize("key", ["version", "port", "nested", "servers"])
def test_a_missing_key_names_the_file_and_the_key(folder, key):
    write(folder, "data.json", {k: v for k, v in VALID.items() if k != key})
    with pytest.raises(SettingsError, match=rf"data\.json: {key}: missing key"):
        read_strict(folder / "data.json", SCHEMA)


def test_the_app_settings_load(folder):
    write(folder, "app.json", APP)
    assert load_app_settings() == AppSettings(
        port=8765,
        ocr_model="best",
        spelling="british",
        confirm_reach=ConfirmReach("new", "change"),
    )


def test_a_wrong_app_setting_names_the_file_and_the_key(folder):
    reach = {"memory": "everything", "documents": "new"}
    write(folder, "app.json", {**APP, "confirm_reach": reach})
    with pytest.raises(SettingsError, match=r"app\.json: confirm_reach\.memory: "):
        load_app_settings()


def test_a_missing_state_file_means_the_defaults(folder):
    assert load_state() == AppState(None, Accessibility(False, False))


def test_saved_state_loads_again_and_leaves_no_temporary_file(folder):
    state = AppState("think", Accessibility(always_highlight=True))
    save_state(state)
    assert load_state() == state
    saved = json.loads((folder / "state.json").read_text(encoding="utf-8"))
    assert saved["version"] == 1
    assert list(folder.glob("*.tmp")) == []


def test_saving_replaces_the_earlier_state(folder):
    save_state(AppState("writing"))
    save_state(AppState("coding", Accessibility(high_contrast=True)))
    assert load_state() == AppState("coding", Accessibility(False, True))


def test_a_broken_state_file_is_refused(folder):
    write(folder, "state.json", {"version": 1, "last_expert": 5})
    with pytest.raises(SettingsError, match=r"state\.json: last_expert: must be str"):
        load_state()


def test_an_unknown_spelling_names_the_file_and_the_key(folder):
    write(folder, "app.json", {**APP, "spelling": "australian"})
    with pytest.raises(SettingsError, match=r"app\.json: spelling: must be one of"):
        load_app_settings()
