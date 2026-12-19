"""Tests for the storage layer: the root guard, the trash, the log and the approval rule."""

from datetime import datetime

import pytest

from llth.storage import Change, Storage, StorageError, needs_approval

MOMENT = datetime(2026, 12, 19, 22, 10, 3)
STAMP = "2026-12-19-221003"


@pytest.fixture
def storage(tmp_path):
    """A storage on an empty root inside the temporary folder, with a fixed clock."""
    root = tmp_path / "root"
    root.mkdir()
    return Storage(root, clock=lambda: MOMENT)


def read(storage, relative):
    return (storage.root / relative).read_text(encoding="utf-8")


def log_lines(storage, month="2026-12"):
    log = storage.root / "LLTH" / "logs" / f"changes-{month}.log"
    return log.read_text(encoding="utf-8").splitlines()


# The root guard


def test_a_path_inside_the_root_resolves_even_if_it_does_not_exist(storage):
    assert storage.resolve("user/notes/a.md") == storage.root / "user/notes/a.md"


def test_a_dot_dot_that_stays_inside_the_root_is_allowed(storage):
    assert storage.resolve("user/../user/a.md") == storage.root / "user/a.md"


def test_an_absolute_path_is_refused(storage):
    with pytest.raises(StorageError, match="must be relative"):
        storage.resolve("/etc/passwd")


@pytest.mark.parametrize("relative", ["../outside.md", "user/../../outside.md"])
def test_a_path_that_leaves_the_root_is_refused(storage, relative):
    with pytest.raises(StorageError, match="outside the root"):
        storage.resolve(relative)


def test_a_link_pointing_outside_the_root_is_refused(storage, tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    (storage.root / "link").symlink_to(outside)
    with pytest.raises(StorageError, match="outside the root"):
        storage.resolve("link/a.md")


@pytest.mark.parametrize("relative", [".", ""])
def test_the_root_itself_is_refused(storage, relative):
    with pytest.raises(StorageError, match="root itself"):
        storage.resolve(relative)


@pytest.mark.parametrize("folder", ["settings", "experts", "run", "trash", "logs"])
def test_the_protected_folders_and_what_is_in_them_are_refused(storage, folder):
    for relative in (f"LLTH/{folder}", f"LLTH/{folder}/a.json"):
        with pytest.raises(StorageError, match=f"does not change LLTH/{folder}"):
            storage.resolve(relative)


@pytest.mark.parametrize(
    "relative", ["LLTH/memory/a.md", "LLTH/sessions/a.md", "user/a.md"]
)
def test_the_other_folders_are_allowed(storage, relative):
    assert storage.resolve(relative) == storage.root / relative


def test_a_refused_change_writes_no_log_and_no_file(storage):
    with pytest.raises(StorageError):
        storage.write("../outside.md", "x")
    assert not (storage.root / "LLTH" / "logs").exists()


# Writing


def test_a_new_file_is_created_as_kind_1(storage):
    change = storage.write("user/notes/a.md", "hello")
    assert change == Change("create", "user/notes/a.md", 1)
    assert read(storage, "user/notes/a.md") == "hello"
    assert not (storage.root / "LLTH" / "trash").exists()


def test_an_existing_file_is_overwritten_as_kind_2_after_its_copy_goes_to_the_trash(
    storage,
):
    storage.write("user/a.md", "old")
    change = storage.write("user/a.md", "new")
    copy = f"LLTH/trash/{STAMP}/user/a.md"
    assert change == Change("overwrite", "user/a.md", 2, trash=copy)
    assert read(storage, "user/a.md") == "new"
    assert read(storage, copy) == "old"


def test_a_write_leaves_no_temporary_file(storage):
    storage.write("user/a.md", "x")
    storage.write("user/a.md", "y")
    assert list(storage.root.rglob("*.tmp")) == []


def test_writing_onto_a_folder_is_refused(storage):
    (storage.root / "user").mkdir()
    with pytest.raises(StorageError, match="is a folder"):
        storage.write("user", "x")


# Appending


def test_appending_adds_text_at_the_end_as_kind_1(storage):
    storage.write("user/a.md", "one\n")
    change = storage.append("user/a.md", "two\n")
    assert change == Change("append", "user/a.md", 1)
    assert read(storage, "user/a.md") == "one\ntwo\n"


def test_appending_to_a_missing_file_creates_it_and_uses_no_trash(storage):
    storage.append("user/new/a.md", "first\n")
    assert read(storage, "user/new/a.md") == "first\n"
    assert not (storage.root / "LLTH" / "trash").exists()


# Moving


def test_a_move_is_kind_2_and_leaves_nothing_behind(storage):
    storage.write("user/a.md", "text")
    change = storage.move("user/a.md", "user/b/c.md")
    assert change == Change("move", "user/a.md", 2, "user/b/c.md")
    assert not (storage.root / "user/a.md").exists()
    assert read(storage, "user/b/c.md") == "text"


def test_a_move_onto_an_existing_file_sends_that_file_to_the_trash(storage):
    storage.write("user/a.md", "mine")
    storage.write("user/b.md", "theirs")
    change = storage.move("user/a.md", "user/b.md")
    copy = f"LLTH/trash/{STAMP}/user/b.md"
    assert change.trash == copy
    assert read(storage, copy) == "theirs"
    assert read(storage, "user/b.md") == "mine"


@pytest.mark.parametrize(
    ("source", "destination", "message"),
    [
        ("user/missing.md", "user/b.md", "not a file"),
        ("user", "user/b.md", "not a file"),
        ("user/a.md", "user", "is a folder"),
        ("user/a.md", "user/a.md", "already there"),
        ("user/a.md", "LLTH/settings/a.json", "does not change"),
    ],
)
def test_a_move_that_cannot_be_made_is_refused_and_changes_nothing(
    storage, source, destination, message
):
    storage.write("user/a.md", "text")
    with pytest.raises(StorageError, match=message):
        storage.move(source, destination)
    assert read(storage, "user/a.md") == "text"


# Deleting


def test_a_delete_is_kind_3_and_moves_the_file_to_the_trash(storage):
    storage.write("user/a.md", "text")
    change = storage.delete("user/a.md")
    copy = f"LLTH/trash/{STAMP}/user/a.md"
    assert change == Change("delete", "user/a.md", 3, trash=copy)
    assert not (storage.root / "user/a.md").exists()
    assert read(storage, copy) == "text"


@pytest.mark.parametrize("relative", ["user/missing.md", "user"])
def test_deleting_what_is_not_a_file_is_refused(storage, relative):
    (storage.root / "user").mkdir()
    with pytest.raises(StorageError, match="not a file"):
        storage.delete(relative)


def test_two_deletes_of_the_same_path_in_one_second_keep_both_copies(storage):
    storage.write("user/a.md", "first")
    first = storage.delete("user/a.md").trash
    storage.write("user/a.md", "second")
    second = storage.delete("user/a.md").trash
    assert first != second
    assert (read(storage, first), read(storage, second)) == ("first", "second")


# The log


def test_every_kind_of_change_adds_one_line_to_the_log(storage):
    storage.write("user/a.md", "1")
    storage.append("user/a.md", "2")
    storage.write("user/a.md", "3")
    storage.move("user/a.md", "user/b.md")
    storage.delete("user/b.md")
    assert log_lines(storage) == [
        "2026-12-19 22:10:03 create user/a.md",
        "2026-12-19 22:10:03 append user/a.md",
        f"2026-12-19 22:10:03 overwrite user/a.md (trash: LLTH/trash/{STAMP}/user/a.md)",
        "2026-12-19 22:10:03 move user/a.md -> user/b.md",
        f"2026-12-19 22:10:03 delete user/b.md (trash: LLTH/trash/{STAMP}/user/b.md)",
    ]


def test_the_log_has_one_file_per_month(storage):
    storage.write("user/a.md", "x")
    storage.clock = lambda: datetime(2027, 1, 2, 8, 0, 0)
    storage.write("user/b.md", "y")
    assert log_lines(storage, "2026-12") == ["2026-12-19 22:10:03 create user/a.md"]
    assert log_lines(storage, "2027-01") == ["2027-01-02 08:00:00 create user/b.md"]


# Which kind of change an action would be


@pytest.mark.parametrize(
    ("action", "expected"),
    [("append", 1), ("move", 2), ("delete", 3)],
)
def test_the_kind_of_a_fixed_action(storage, action, expected):
    assert storage.kind(action, "user/a.md") == expected


def test_a_write_is_kind_1_for_a_new_file_and_kind_2_for_an_existing_one(storage):
    assert storage.kind("write", "user/a.md") == 1
    storage.write("user/a.md", "x")
    assert storage.kind("write", "user/a.md") == 2


def test_an_unknown_action_is_refused(storage):
    with pytest.raises(ValueError, match="unknown action"):
        storage.kind("shred", "user/a.md")


# The approval rule


@pytest.mark.parametrize("reach", ["new", "change", "all"])
@pytest.mark.parametrize("kind", [1, 2, 3])
def test_ask_always_asks(reach, kind):
    assert needs_approval("ask", reach, kind) is True


@pytest.mark.parametrize(
    ("reach", "asks_for"),
    [("new", {2, 3}), ("change", {3}), ("all", set())],
)
def test_auto_asks_only_beyond_the_reach(reach, asks_for):
    assert {k for k in (1, 2, 3) if needs_approval("auto", reach, k)} == asks_for


def test_an_unknown_setting_or_reach_is_refused():
    with pytest.raises(ValueError, match="Confirm setting"):
        needs_approval("plan", "new", 1)
    with pytest.raises(ValueError, match="reach"):
        needs_approval("auto", "everything", 1)
