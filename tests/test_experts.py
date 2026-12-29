"""Tests for reading the expert files."""

import json

import pytest

from llth import experts
from llth.experts import Expert, load_experts, system_message

FIELDS = {
    "name": "Writing",
    "order": 1,
    "server": "S1",
    "effort": "low",
    "max_tokens": 4000,
    "description": "Letters, drafts, rewording",
    "instructions": "",
}
VALID = {"version": 1, **FIELDS}


@pytest.fixture
def folder(tmp_path, monkeypatch):
    """An empty experts folder, in place of the real one."""
    monkeypatch.setattr(experts, "EXPERTS_DIR", tmp_path)
    return tmp_path


def write(folder, name, data=VALID):
    (folder / f"{name}.json").write_text(json.dumps(data), encoding="utf-8")


def test_a_valid_file_loads_as_an_expert(folder):
    write(folder, "writing")
    assert load_experts() == {"writing": Expert(**FIELDS)}


def test_experts_come_out_in_their_order_not_by_file_name(folder):
    write(folder, "first_by_name", {**VALID, "order": 2})
    write(folder, "second_by_name", {**VALID, "order": 1})
    assert list(load_experts()) == ["second_by_name", "first_by_name"]


def test_broken_json_names_the_file(folder):
    (folder / "broken.json").write_text("{not json", encoding="utf-8")
    with pytest.raises(ValueError, match=r"broken\.json"):
        load_experts()


def test_an_unknown_key_names_the_file_and_the_key(folder):
    write(folder, "extra", {**VALID, "colour": "red"})
    with pytest.raises(ValueError, match=r"extra\.json.*colour"):
        load_experts()


def test_a_missing_key_names_the_file_and_the_key(folder):
    write(folder, "short", {k: v for k, v in VALID.items() if k != "max_tokens"})
    with pytest.raises(ValueError, match=r"short\.json.*max_tokens"):
        load_experts()


@pytest.mark.parametrize(
    ("changes", "pattern"),
    [
        ({"max_tokens": "4000"}, r"max_tokens: must be int"),
        ({"effort": "loud"}, r"effort: must be one of"),
        ({"order": True}, r"order: must be int"),
        ({"version": 2}, r"version: must be 1"),
    ],
)
def test_a_wrong_value_names_the_file_and_the_key(folder, changes, pattern):
    write(folder, "wrong", {**VALID, **changes})
    with pytest.raises(ValueError, match=rf"wrong\.json: {pattern}"):
        load_experts()


def test_a_file_without_a_version_is_refused(folder):
    write(folder, "old", FIELDS)
    with pytest.raises(ValueError, match=r"old\.json: version: missing key"):
        load_experts()


@pytest.mark.parametrize(
    ("spelling", "line"),
    [
        ("british", "Write British English."),
        ("american", "Write American English."),
        ("both", "Match the spelling of the user's text."),
    ],
)
def test_each_spelling_has_its_line_and_code_stays_american(spelling, line):
    message = system_message("Identity.", spelling, "")
    assert message == f"Identity.\n\n{line} Write code in American English."


@pytest.fixture
def own(folder, monkeypatch):
    """The user's experts folder, beside the program's."""
    path = folder / "own"
    path.mkdir()
    monkeypatch.setattr(experts, "USER_EXPERTS_DIR", path)
    return path


def test_a_users_expert_is_added_in_its_order(folder, own):
    write(folder, "writing", {**VALID, "order": 2})
    write(own, "poetry", {**VALID, "name": "Poetry", "order": 1})
    assert list(load_experts()) == ["poetry", "writing"]


def test_a_users_file_replaces_the_expert_of_the_same_name(folder, own):
    write(folder, "writing")
    write(own, "writing", {**VALID, "effort": "high"})
    assert load_experts() == {"writing": Expert(**{**FIELDS, "effort": "high"})}


def test_a_broken_user_file_is_named(folder, own):
    write(own, "mine", {**VALID, "colour": "red"})
    with pytest.raises(ValueError, match=r"mine\.json.*colour"):
        load_experts()
