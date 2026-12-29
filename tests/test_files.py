"""/delete and /move: what can be picked, and what happens to the file."""

from datetime import date

import pytest

from llth import files
from llth.data_root import create_missing
from llth.memory import INDEX, Refused, draft, save
from llth.storage import Storage

DOCUMENT = "user/documents/originals/letter.txt"


@pytest.fixture
def storage(tmp_path):
    create_missing(tmp_path / "root")
    storage = Storage(tmp_path / "root")
    (storage.root / DOCUMENT).write_text("Dear", encoding="utf-8")
    return storage


def remember(storage, fact):
    memory = draft(storage, fact, date(2026, 12, 30))
    save(storage, memory)
    return memory.path


def act(storage, path, folder=None):
    change = files.draft(storage, path, folder)
    files.carry_out(storage, change)
    return change


def trashed(storage):
    return sorted(p.name for p in storage.root.glob("LLTH/trash/**/*") if p.is_file())


def test_protected_hidden_and_linked_places_are_not_shown(storage, tmp_path):
    (storage.root / "user" / ".secret").write_text("x")
    (storage.root / "user" / "out").symlink_to(tmp_path)
    (storage.root / "user" / "alias.txt").symlink_to(storage.root / DOCUMENT)
    assert files.listing(storage, "")["folders"] == ["LLTH", "user"]
    assert files.listing(storage, "LLTH") == {
        "folders": ["handoffs", "memory", "sessions"],
        "files": [],
    }
    assert files.listing(storage, "user")["files"] == []


@pytest.mark.parametrize(
    "path",
    [
        "LLTH/settings/app.json",
        "../outside",
        "/etc/passwd",
        "user/../LLTH/settings/app.json",
        "user/alias.txt",
        "user",
        "user/gone",
        "",
    ],
)
def test_only_a_plain_file_under_the_root_can_be_picked(storage, path):
    (storage.root / "user" / "alias.txt").symlink_to(storage.root / DOCUMENT)
    with pytest.raises(Refused):
        files.draft(storage, path, None)


@pytest.mark.parametrize(
    "folder",
    ["", "LLTH/settings", "LLTH/trash", "..", "user/none", DOCUMENT]
    + ["user/documents/originals"],
)
def test_a_move_goes_only_into_another_existing_folder(storage, folder):
    with pytest.raises(Refused):
        files.draft(storage, DOCUMENT, folder)


def test_a_delete_goes_to_the_trash(storage):
    change = act(storage, DOCUMENT)
    assert (change.kind, change.domain) == (3, "documents")
    assert not (storage.root / DOCUMENT).exists()
    assert trashed(storage) == ["letter.txt"]


def test_a_move_keeps_what_it_replaces_in_the_trash(storage):
    there = storage.root / "user" / "code" / "letter.txt"
    there.write_text("old")
    change = act(storage, DOCUMENT, "user/code")
    assert (change.kind, change.replaces) == (2, True)
    assert there.read_text() == "Dear"
    assert trashed(storage) == ["letter.txt"]


@pytest.mark.parametrize("folder", [None, "user/code"])
def test_a_memory_that_leaves_takes_only_its_index_line(storage, folder):
    first, second = remember(storage, "tea"), remember(storage, "tea time")
    change = act(storage, first, folder)
    assert change.domain == "memory"
    index = (storage.root / INDEX).read_text(encoding="utf-8")
    assert index == "- [tea-time](tea-time.md): tea time\n"
    assert (storage.root / second).exists()
    assert "index.md" in trashed(storage)  # the index as it was
