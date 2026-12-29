"""Carries out every change of the user's files under the root (ADR-007 §6)."""

import shutil
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from llth.settings import REACH

PROTECTED = ("LLTH/settings", "LLTH/experts", "LLTH/run", "LLTH/trash", "LLTH/logs")
CONFIRM = ("ask", "auto")


class StorageError(ValueError):
    """A change that LLTH refuses to make."""


@dataclass(frozen=True)
class Change:
    """What one change did. Paths are relative to the root."""

    action: str
    path: str
    kind: int
    destination: str | None = None
    trash: str | None = None


def needs_approval(setting: str, reach: str, kind: int) -> bool:
    """True when LLTH must ask first: ask always asks, auto asks beyond the reach."""
    if setting not in CONFIRM:
        raise ValueError(f"unknown Confirm setting: {setting}")
    if reach not in REACH:
        raise ValueError(f"unknown reach: {reach}")
    return setting == "ask" or kind > REACH.index(reach) + 1


class Storage:
    """The user's files under one root. All writing, moving and deleting goes here."""

    def __init__(self, root: Path, clock: Callable[[], datetime] = datetime.now):
        self.root = root.resolve()
        self.clock = clock

    def resolve(self, relative: str) -> Path:
        """The absolute path of a path given relative to the root, if it is allowed."""
        if Path(relative).is_absolute():
            raise StorageError(f"{relative}: must be relative to the root")
        target = (self.root / relative).resolve()
        if not target.is_relative_to(self.root):
            raise StorageError(f"{relative}: outside the root")
        if target == self.root:
            raise StorageError("the root itself cannot be changed")
        for folder in PROTECTED:
            protected = (self.root / folder).resolve()
            if target.is_relative_to(protected):
                raise StorageError(f"{relative}: LLTH does not change {folder}")
        return target

    def kind(self, action: str, relative: str) -> int:
        """The kind of change (1 to 3) that an action on this path would be."""
        if action == "write":
            return 2 if self.resolve(relative).exists() else 1
        try:
            return {"append": 1, "move": 2, "delete": 3}[action]
        except KeyError:
            raise ValueError(f"unknown action: {action}") from None

    def make_folder(self, relative: str) -> None:
        """Create a folder if it is missing; the log records files, not folders."""
        self.resolve(relative).mkdir(parents=True, exist_ok=True)

    def write(self, relative: str, text: str) -> Change:
        """Create the file, or overwrite it after copying the old one to the trash."""
        target = self.resolve(relative)
        if target.is_dir():
            raise StorageError(f"{relative}: is a folder")
        replaced = target.is_file()
        trash = self.copy_to_trash(target) if replaced else None
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary = target.with_name(target.name + ".tmp")
        temporary.write_text(text, encoding="utf-8")
        temporary.replace(target)
        action, kind = ("overwrite", 2) if replaced else ("create", 1)
        return self.record(Change(action, self.name(target), kind, trash=trash))

    def append(self, relative: str, text: str) -> Change:
        """Add text to the end of a file; the file is created if it does not exist."""
        target = self.resolve(relative)
        if target.is_dir():
            raise StorageError(f"{relative}: is a folder")
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("a", encoding="utf-8") as file:
            file.write(text)
        return self.record(Change("append", self.name(target), 1))

    def move(self, relative: str, destination: str) -> Change:
        """Move a file; a file already at the destination goes to the trash first."""
        source, target = self.resolve(relative), self.resolve(destination)
        if not source.is_file():
            raise StorageError(f"{relative}: not a file")
        if target.is_dir():
            raise StorageError(f"{destination}: is a folder")
        if source == target:
            raise StorageError(f"{relative}: already there")
        trash = self.move_to_trash(target) if target.is_file() else None
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(source, target)
        change = Change("move", self.name(source), 2, self.name(target), trash)
        return self.record(change)

    def delete(self, relative: str) -> Change:
        """Delete a file by moving it to the trash."""
        target = self.resolve(relative)
        if not target.is_file():
            raise StorageError(f"{relative}: not a file")
        change = Change(
            "delete", self.name(target), 3, trash=self.move_to_trash(target)
        )
        return self.record(change)

    def name(self, path: Path) -> str:
        """A path under the root, written relative to it with forward slashes."""
        return path.relative_to(self.root).as_posix()

    def trash_path(self, target: Path) -> Path:
        """A free place in the trash for this file, under a folder named by the time."""
        stamp = self.clock().strftime("%Y-%m-%d-%H%M%S")
        number = 1
        while True:
            folder = stamp if number == 1 else f"{stamp}-{number}"
            candidate = self.root / "LLTH" / "trash" / folder / self.name(target)
            if not candidate.exists():
                candidate.parent.mkdir(parents=True, exist_ok=True)
                return candidate
            number += 1

    def copy_to_trash(self, target: Path) -> str:
        """Copy a file to the trash and return the copy's path under the root."""
        copy = self.trash_path(target)
        shutil.copy2(target, copy)
        return self.name(copy)

    def move_to_trash(self, target: Path) -> str:
        """Move a file to the trash and return its new path under the root."""
        destination = self.trash_path(target)
        shutil.move(target, destination)
        return self.name(destination)

    def record(self, change: Change) -> Change:
        """Add the change to this month's log, in every Confirm setting."""
        now = self.clock()
        what = change.path
        if change.destination:
            what += f" -> {change.destination}"
        line = f"{now:%Y-%m-%d %H:%M:%S} {change.action} {what}"
        if change.trash:
            line += f" (trash: {change.trash})"
        logs = self.root / "LLTH" / "logs"
        logs.mkdir(parents=True, exist_ok=True)
        with (logs / f"changes-{now:%Y-%m}.log").open("a", encoding="utf-8") as log:
            log.write(line + "\n")
        return change
