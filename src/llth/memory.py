"""Builds a memory from the user's words and saves it (ADR-007 §3); no model."""

import json
import re
from dataclasses import dataclass
from datetime import date

from llth.storage import Storage

FOLDER = "LLTH/memory"
INDEX = f"{FOLDER}/index.md"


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
