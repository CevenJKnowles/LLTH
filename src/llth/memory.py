"""Saves memories and builds the start block (ADR-007 §3); no model is called."""

import json
import re
from dataclasses import dataclass
from datetime import date

from llth.storage import Storage

FOLDER = "LLTH/memory"
INDEX = f"{FOLDER}/index.md"
TOKEN_LIMIT = 1000  # of the start block
# the start block: each file and the heading over it, in order
START_FILES = (
    ("user/preferences/about-me.md", "About the user"),
    ("user/preferences/style.md", "The user's style"),
    ("user/preferences/defaults.md", "The user's defaults"),
    (INDEX, "Memories"),
    ("LLTH/handoffs/HANDOFF.md", "Handoff from earlier work"),
)


class MemoryRefused(ValueError):
    """There is nothing to remember, or it is remembered already."""


@dataclass(frozen=True)
class Memory:
    path: str  # relative to the root
    fact: str  # on one line
    text: str  # the file
    index_line: str


def quote(text: str) -> str:
    """A frontmatter value that cannot be read as anything but this text."""
    return json.dumps(text, ensure_ascii=False)


def draft(storage: Storage, fact: str, today: date) -> Memory:
    """The memory that remembering fact would save; nothing is written."""
    fact = " ".join(fact.split())
    if not fact:
        raise MemoryRefused("There is nothing to remember.")
    folder = storage.root / FOLDER
    description = f"description: {quote(fact)}"
    for path in folder.glob("*.md"):
        head = path.read_text(encoding="utf-8", errors="replace").split("\n")[:5]
        if path.name != "index.md" and description in head:
            raise MemoryRefused(f"Already remembered: {FOLDER}/{path.name}")
    words = re.findall(r"[^\W_]+", re.sub("['’]", "", fact.lower()))
    stem = "-".join(words[:5])[:60].rstrip("-") or "memory"
    name, number = stem, 1
    while name == "index" or (folder / f"{name}.md").exists():
        number += 1
        name = f"{stem}-{number}"
    front = f"name: {quote(name)}\n{description}\ncreated: {quote(today.isoformat())}"
    return Memory(
        f"{FOLDER}/{name}.md",
        fact,
        f"---\n{front}\n---\n\n{fact}\n",
        f"- [{name}]({name}.md): {fact}\n",
    )


def save(storage: Storage, memory: Memory) -> None:
    """Write the memory file, then add its line to the index."""
    storage.write(memory.path, memory.text)
    index = storage.root / INDEX
    before = index.read_bytes() if index.is_file() else b""
    gap = "\n" if before and not before.endswith(b"\n") else ""  # edited by hand
    storage.append(INDEX, gap + memory.index_line)


@dataclass(frozen=True)
class StartBlock:
    text: str  # empty when no file has anything to say
    largest: str  # the path of the longest part


def body(text: str) -> str:
    """A file without its frontmatter."""
    return re.sub(r"\A---\n.*?^---$", "", text, flags=re.DOTALL | re.MULTILINE).strip()


def start_block(storage: Storage) -> StartBlock:
    """What every expert reads at the start of a conversation."""
    parts = {}
    for name, heading in START_FILES:
        path = storage.resolve(name)
        if not path.is_file():
            continue
        if text := body(path.read_text(encoding="utf-8-sig", errors="replace")):
            parts[name] = f"## {heading}\n\n{text}"
    largest = max(parts, key=lambda name: len(parts[name]), default="")
    return StartBlock("\n\n".join(parts.values()), largest)
