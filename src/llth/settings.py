"""Reads and checks the settings files, and writes state.json (ADR-007 §5)."""

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from types import UnionType
from typing import Any, NoReturn

from llth.paths import SETTINGS_DIR

VERSION = 1
REACH = ("new", "change", "all")
SPELLINGS = ("british", "american", "both")


class SettingsError(ValueError):
    """A settings or expert file is missing, broken or not in its format."""


@dataclass(frozen=True)
class Each:
    """The schema of an object with any keys whose values all match one schema."""

    schema: Any


@dataclass(frozen=True)
class ConfirmReach:
    memory: str
    documents: str


@dataclass(frozen=True)
class AppSettings:
    port: int
    ocr_model: str
    spelling: str
    confirm_reach: ConfirmReach


@dataclass(frozen=True)
class Accessibility:
    always_highlight: bool = False
    high_contrast: bool = False


@dataclass(frozen=True)
class AppState:
    last_expert: str | None = None
    accessibility: Accessibility = Accessibility()


APP_SCHEMA = {
    "port": int,
    "ocr_model": ("best", "fast"),
    "spelling": SPELLINGS,
    "confirm_reach": {"memory": REACH, "documents": REACH},
}
STATE_SCHEMA = {
    "last_expert": str | None,
    "accessibility": {"always_highlight": bool, "high_contrast": bool},
}


def fail(name: str, where: str, message: str) -> NoReturn:
    """Raise a SettingsError that names the file and, when given, the key."""
    raise SettingsError(
        f"{name}: {where}: {message}" if where else f"{name}: {message}"
    )


def key_path(where: str, key: str) -> str:
    return f"{where}.{key}" if where else key


def describe(choices: tuple) -> str:
    if len(choices) == 1:
        return f"must be {choices[0]}"
    return "must be one of " + ", ".join(map(str, choices))


def in_choices(value: Any, choices: tuple) -> bool:
    """True when value equals a choice of the same type (so true is not 1)."""
    return any(type(value) is type(c) and value == c for c in choices)


def has_type(value: Any, expected: type | UnionType) -> bool:
    """True when value is of the expected type; a bool is not an int."""
    if isinstance(value, bool) and expected is int:
        return False
    return isinstance(value, expected)


def type_name(expected: type | UnionType) -> str:
    return expected.__name__ if isinstance(expected, type) else str(expected)


def check(value: Any, schema: Any, name: str, where: str = "") -> None:
    """Raise SettingsError, naming the file and the key, if value does not fit schema.

    A schema is a type, a tuple of allowed values, a one-item list (a list of that
    schema), Each (an object with any keys) or a dict (an object with exactly these keys).
    """
    if isinstance(schema, dict | Each) and not isinstance(value, dict):
        fail(name, where, "must be a JSON object")
    if isinstance(schema, dict):
        for key in value:
            if key not in schema:
                fail(name, key_path(where, key), "unknown key")
        for key, sub in schema.items():
            if key not in value:
                fail(name, key_path(where, key), "missing key")
            check(value[key], sub, name, key_path(where, key))
    elif isinstance(schema, Each):
        for key, item in value.items():
            check(item, schema.schema, name, key_path(where, key))
    elif isinstance(schema, list):
        if not isinstance(value, list):
            fail(name, where, "must be a list")
        for index, item in enumerate(value):
            check(item, schema[0], name, f"{where}[{index}]")
    elif isinstance(schema, tuple):
        if not in_choices(value, schema):
            fail(name, where, f"{describe(schema)} (found {value!r})")
    elif not has_type(value, schema):
        found = type(value).__name__
        fail(name, where, f"must be {type_name(schema)} (found {found})")


def read_strict(path: Path, schema: dict[str, Any]) -> dict[str, Any]:
    """Read a JSON file and check it against schema; version 1 is required.

    The returned data does not include the version.
    """
    if not path.is_file():
        fail(path.name, "", f"file not found in {path.parent}")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as error:
        raise SettingsError(f"{path.name}: {error}") from error
    check(data, {"version": (VERSION,), **schema}, path.name)
    return {key: value for key, value in data.items() if key != "version"}


def load_app_settings() -> AppSettings:
    """Load app.json from the settings folder."""
    data = read_strict(SETTINGS_DIR / "app.json", APP_SCHEMA)
    return AppSettings(
        port=data["port"],
        ocr_model=data["ocr_model"],
        spelling=data["spelling"],
        confirm_reach=ConfirmReach(**data["confirm_reach"]),
    )


def load_state() -> AppState:
    """Load state.json; a missing file means the defaults."""
    path = SETTINGS_DIR / "state.json"
    if not path.is_file():
        return AppState()
    data = read_strict(path, STATE_SCHEMA)
    return AppState(data["last_expert"], Accessibility(**data["accessibility"]))


def save_state(state: AppState) -> None:
    """Write state.json through a temporary file, so that it is never half written."""
    path = SETTINGS_DIR / "state.json"
    data = {
        "version": VERSION,
        "last_expert": state.last_expert,
        "accessibility": asdict(state.accessibility),
    }
    temporary = path.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)
