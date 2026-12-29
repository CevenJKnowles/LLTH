"""Session notes and handoffs: what the model is asked, and the file (ADR-007 §3)."""

import re
from dataclasses import dataclass
from datetime import datetime

from llth.memory import Refused, body, quote, slug
from llth.storage import Storage

SECTIONS = {
    "note": ("Asked", "Done", "Decided", "Open"),
    "handoff": ("State", "Next", "Open"),
}
TASKS = {
    "note": "Write a session note: a record of what happened in this conversation.",
    "handoff": "Write a handoff: what a new session needs to read first to carry on.",
}


@dataclass(frozen=True)
class Note:
    path: str  # relative to the root
    text: str  # the file
    kind: int  # of the change (ADR-007 §6)

    @property
    def saved(self) -> str:
        return self.path

    @property
    def shown(self) -> dict:
        """What the user sees before approving."""
        return {"path": self.path, "replaces": self.kind == 2}


def folder(project: str | None, kind: str) -> str:
    if project:
        return f"user/projects/{project}" + ("/notes" if kind == "note" else "")
    return "LLTH/sessions" if kind == "note" else "LLTH/handoffs"


def instruction(storage: Storage, kind: str, project: str | None = None) -> str:
    """The request added after the conversation; a handoff builds on the last one."""
    headings = ", ".join(f"## {name}" for name in SECTIONS[kind])
    text = (
        f"{TASKS[kind]} Begin with one line holding a short title, as '# Title'. "
        f"Then give these sections, in this order: {headings}. Use only what was "
        "said, be brief, and write '-' under a section with nothing to put in it. "
        "Answer with the document alone."
    )
    earlier = ""
    if kind == "handoff":
        current = storage.resolve(f"{folder(project, kind)}/HANDOFF.md")
        if current.is_file():
            old = body(current.read_text(encoding="utf-8-sig", errors="replace"))
            text += f"\n\nThe handoff so far, to bring up to date:\n\n{old}"
            earlier = " and from the handoff so far"
    # said last, where a small model heeds it most
    return (
        f"{text}\n\nImportant: your replies above may contain example text with "
        f"made-up details. Take facts only from what the user wrote{earlier}. Of your "
        "replies, say only what kind of help was given."
    )


def draft(
    storage: Storage,
    kind: str,
    answer: str,
    expert: str,
    project: str | None,
    now: datetime,
) -> Note:
    """The file that saving the model's answer would write; nothing is written."""
    text = answer.strip()
    if fenced := re.fullmatch(r"```\w*\n(.*)\n```", text, re.DOTALL):
        text = fenced[1].strip()  # the whole answer put in a code block
    title = "Session note" if kind == "note" else "Handoff"
    if heading := re.match(r"#{1,6}[ \t]+(.+)", text):
        title = heading[1].strip(" #*") or title
        text = text[heading.end() :].strip()
    if not text:
        raise Refused("The draft is empty.")
    date = f"{now:%Y-%m-%d}"
    front = (
        f"title: {quote(title)}\ndate: {quote(date)}\n"
        f"expert: {quote(expert)}\nproject: {quote(project or '')}"
    )
    content = f"---\n{front}\n---\n\n{text}\n"
    place = folder(project, kind)
    if kind == "handoff":
        path = f"{place}/HANDOFF.md"
    else:
        stem = f"{date}-{now:%H%M}-{slug(title) or 'note'}"
        path, number = f"{place}/{stem}.md", 1
        while storage.resolve(path).exists():
            number += 1
            path = f"{place}/{stem}-{number}.md"
    return Note(path, content, storage.kind("write", path))


def save(storage: Storage, note: Note) -> None:
    storage.write(note.path, note.text)
