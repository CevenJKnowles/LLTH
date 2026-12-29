"""What /delete and /move may pick, and carrying them out (ADR-007 §3 and §6)."""

import re
from dataclasses import dataclass
from pathlib import Path

from llth.memory import FOLDER as MEMORY_FOLDER
from llth.memory import INDEX, Refused
from llth.storage import Storage, StorageError


@dataclass(frozen=True)
class FileChange:
    path: str  # the file, relative to the root
    destination: str | None  # where a move puts it; None for a delete
    replaces: bool  # a file is already at the destination

    @property
    def saved(self) -> str:
        return self.destination or self.path

    @property
    def kind(self) -> int:
        """Delete is kind 3 and move is kind 2 (ADR-007 §6)."""
        return 3 if self.destination is None else 2

    @property
    def domain(self) -> str:
        """Which reach of app.json applies, by where the file is."""
        return "memory" if self.path.startswith("LLTH/") else "documents"

    @property
    def shown(self) -> dict:
        """What the user sees before approving."""
        return {
            "path": self.path,
            "destination": self.destination,
            "replaces": self.replaces,
        }


def pick(storage: Storage, relative: str) -> Path:
    """The path, if the user may pick it: no hidden, linked or protected one."""
    try:
        target = storage.resolve(relative)
    except StorageError as error:
        raise Refused(str(error)) from error
    hidden = any(part.startswith(".") for part in Path(relative).parts)
    if hidden or target != storage.root / relative:  # a link or ".." moves it
        raise Refused(f"{relative}: not a file or folder to pick")
    return target


def listing(storage: Storage, folder: str) -> dict[str, list[str]]:
    """The folders and files to show in one folder; "" is the root."""
    here = pick(storage, folder) if folder else storage.root
    if not here.is_dir():
        raise Refused(f"There is no folder {folder}.")
    found = {"folders": [], "files": []}
    for entry in sorted(here.iterdir(), key=lambda p: p.name.lower()):
        if entry.is_symlink():
            continue
        try:
            pick(storage, storage.name(entry))
        except Refused:
            continue
        found["folders" if entry.is_dir() else "files"].append(entry.name)
    return found


def draft(storage: Storage, path: str, folder: str | None) -> FileChange:
    """The delete of path, or its move into folder; nothing is changed."""
    source = pick(storage, path)
    if not source.is_file():
        raise Refused(f"There is no file {path}.")
    if folder is None:
        return FileChange(storage.name(source), None, replaces=False)
    if not folder or not (place := pick(storage, folder)).is_dir():
        raise Refused("A file can be moved only into an existing folder.")
    target = place / source.name
    if target == source:
        raise Refused(f"{path} is already in that folder.")
    name = storage.name(target)
    pick(storage, name)
    return FileChange(storage.name(source), name, target.is_file())


def carry_out(storage: Storage, change: FileChange) -> None:
    """Delete or move; a memory that leaves its folder leaves the index too."""
    memory = Path(change.path)
    listed = memory.parent.as_posix() == MEMORY_FOLDER and change.path != INDEX
    if change.destination is None:
        storage.delete(change.path)
    else:
        storage.move(change.path, change.destination)
    index = storage.root / INDEX
    if listed and index.is_file():
        line = rf"^- \[[^\]]*\]\({re.escape(memory.name)}\):.*\n?"
        before = index.read_text(encoding="utf-8")
        if (after := re.sub(line, "", before, flags=re.MULTILINE)) != before:
            storage.write(INDEX, after)
