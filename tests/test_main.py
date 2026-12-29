"""Tests for starting the app."""

import pytest

from llth import __main__ as main_module
from llth.settings import AppSettings, ConfirmReach, SettingsError

APP = AppSettings(8765, "best", "british", ConfirmReach("new", "new"))


def refuse(message):
    def raise_error():
        raise SettingsError(message)

    return raise_error


def test_a_wrong_app_file_ends_the_start_with_its_message(monkeypatch):
    monkeypatch.setattr(main_module, "load_app_settings", refuse("app.json: port: bad"))
    with pytest.raises(SystemExit) as end:
        main_module.main()
    assert end.value.code == "LLTH cannot start: app.json: port: bad"


def test_a_wrong_state_ends_the_start_with_its_message(monkeypatch):
    monkeypatch.setattr(main_module, "load_app_settings", lambda: APP)
    monkeypatch.setattr(main_module, "current_state", refuse("think.json: server: bad"))
    with pytest.raises(SystemExit) as end:
        main_module.main()
    assert end.value.code == "LLTH cannot start: think.json: server: bad"


def test_a_missing_app_file_is_named():
    with pytest.raises(SystemExit) as end:
        main_module.main()
    assert "app.json: file not found" in end.value.code


def test_a_port_in_use_ends_the_start(monkeypatch):
    monkeypatch.setattr(main_module, "load_app_settings", lambda: APP)
    monkeypatch.setattr(main_module, "current_state", lambda: None)
    monkeypatch.setattr(main_module, "port_is_free", lambda port: False)
    with pytest.raises(SystemExit) as end:
        main_module.main()
    assert end.value.code == "Port 8765 is already in use."


def test_the_web_server_starts_on_the_configured_port(monkeypatch):
    started = []
    monkeypatch.setattr(main_module, "load_app_settings", lambda: APP)
    monkeypatch.setattr(main_module, "current_state", lambda: None)
    monkeypatch.setattr(main_module, "port_is_free", lambda port: True)
    monkeypatch.setattr(
        main_module.uvicorn, "run", lambda *a, **k: started.append((a, k))
    )
    main_module.main()
    assert started == [((main_module.app,), {"host": "127.0.0.1", "port": 8765})]


def test_the_start_creates_and_names_what_is_missing(monkeypatch, capsys):
    monkeypatch.setattr(main_module, "load_app_settings", lambda: APP)
    monkeypatch.setattr(main_module, "current_state", lambda: None)
    monkeypatch.setattr(main_module, "port_is_free", lambda port: True)
    monkeypatch.setattr(main_module.uvicorn, "run", lambda *a, **k: None)
    main_module.main()
    output = capsys.readouterr().out
    assert "LLTH created LLTH/settings/app.json with default settings." in output
    assert "LLTH created user/preferences/style.md." in output
