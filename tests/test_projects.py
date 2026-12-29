"""Projects: what is created, listed and refused, and what the experts read."""

from datetime import date

import pytest

from llth.memory import Refused, start_block
from llth.projects import FOLDER, check_project, create, draft, list_projects
from llth.storage import Storage

TODAY = date(2026, 12, 30)


@pytest.fixture
def storage(tmp_path):
    return Storage(tmp_path)


def new(storage, name):
    project = draft(storage, name)
    create(storage, project, TODAY)
    return project


def test_a_new_project_has_its_folders_and_an_empty_about(storage):
    project = new(storage, ' Rent  dispute: the "Müller" flat ')
    assert project.key == "rent-dispute-the-müller-flat"
    folder = storage.root / FOLDER / project.key
    found = {p.relative_to(folder).as_posix() for p in folder.rglob("*")}
    assert found == {
        "PROJECT.md",
        "notes",
        "documents",
        "documents/originals",
        "documents/converted",
        "documents/outputs",
        "code",
        "outputs",
    }
    assert (folder / "PROJECT.md").read_text(encoding="utf-8") == (
        '---\nname: "Rent dispute: the \\"Müller\\" flat"\ncreated: "2026-12-30"\n---\n'
    )
    assert list_projects(storage)[0].name == 'Rent dispute: the "Müller" flat'


@pytest.mark.parametrize("name", ["", "  ", "Taken", "TAKEN!"])
def test_no_name_or_a_taken_one_is_refused(storage, name):
    new(storage, "taken")
    with pytest.raises(Refused):
        draft(storage, name)


def test_folders_made_by_hand_are_projects_and_others_are_not(storage, tmp_path):
    projects = storage.root / FOLDER
    (projects / "by hand").mkdir(parents=True)
    (projects / "plain").mkdir()
    (projects / "plain" / "PROJECT.md").write_text("---\nname: Plain one\n---\n")
    (projects / ".hidden").mkdir()
    (projects / "a-file").write_text("x")
    (projects / "link").symlink_to(tmp_path)
    assert [p.name for p in list_projects(storage)] == ["by hand", "Plain one"]
    check_project(storage, "by hand")
    for key in ("link", "a-file", "gone", "..", "by hand/..", "plain/notes"):
        with pytest.raises(Refused):
            check_project(storage, key)


def test_a_project_brings_its_own_about_and_handoff(storage):
    new(storage, "flat")
    folder = storage.root / FOLDER / "flat"
    (folder / "HANDOFF.md").write_text("Next: write back.")
    other = storage.root / "LLTH" / "handoffs"
    other.mkdir(parents=True)
    (other / "HANDOFF.md").write_text("Other work.")
    block = start_block(storage, "flat")
    assert block.text == "## Handoff from earlier work\n\nNext: write back."
    assert block.project == "flat"
    assert "Other work." in start_block(storage).text
    with (folder / "PROJECT.md").open("a") as about:
        about.write("A dispute about rent.\n")
    assert start_block(storage, "flat").text.startswith(
        "## About the project\n\nA dispute about rent."
    )
