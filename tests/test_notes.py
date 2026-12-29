"""Session notes and handoffs: the request to the model and the file."""

from datetime import datetime

import pytest

from llth import notes
from llth.memory import Refused
from llth.storage import Storage

NOW = datetime(2026, 12, 30, 9, 5)
ANSWER = "# Rent: the reply\n\n## Asked\n\nA letter.\n"


@pytest.fixture
def storage(tmp_path):
    return Storage(tmp_path)


def draft(storage, kind="note", answer=ANSWER, project=None):
    return notes.draft(storage, kind, answer, "Writing", project, NOW)


def test_a_note_is_named_by_time_and_title_and_never_overwrites(storage):
    note = draft(storage)
    assert note.path == "LLTH/sessions/2026-12-30-0905-rent-the-reply.md"
    assert note.text == (
        '---\ntitle: "Rent: the reply"\ndate: "2026-12-30"\nexpert: "Writing"\n'
        'project: ""\n---\n\n## Asked\n\nA letter.\n'
    )
    assert note.kind == 1
    notes.save(storage, note)
    assert draft(storage).path.endswith("-rent-the-reply-2.md")


@pytest.mark.parametrize(
    "kind, project, path",
    [
        ("note", "flat", "user/projects/flat/notes/2026-12-30-0905-rent-the-reply.md"),
        ("handoff", "flat", "user/projects/flat/HANDOFF.md"),
        ("handoff", None, "LLTH/handoffs/HANDOFF.md"),
    ],
)
def test_where_notes_and_handoffs_go(storage, kind, project, path):
    assert draft(storage, kind, project=project).path == path


def test_a_second_handoff_replaces_the_first_and_builds_on_it(storage):
    assert "so far" not in notes.instruction(storage, "handoff")
    notes.save(storage, draft(storage, "handoff"))
    assert draft(storage, "handoff").kind == 2
    asked = notes.instruction(storage, "handoff")
    assert "to bring up to date:\n\n## Asked\n\nA letter.\n\nImportant:" in asked
    assert "and from the handoff so far" in asked
    assert "## State, ## Next, ## Open" in asked
    assert "A letter." not in notes.instruction(storage, "note")


@pytest.mark.parametrize(
    "answer, title",
    [
        ("```markdown\n# Fenced\n\nText\n```", "Fenced"),
        ("No heading, only text", "Session note"),
        ("## **Bold** title ##\nText", "Bold** title"),
    ],
)
def test_a_title_is_taken_from_whatever_the_model_wrote(storage, answer, title):
    assert f'title: "{title}"' in draft(storage, answer=answer).text


@pytest.mark.parametrize("answer", ["", "  ", "# Only a title"])
def test_an_empty_draft_is_refused(storage, answer):
    with pytest.raises(Refused):
        draft(storage, answer=answer)
