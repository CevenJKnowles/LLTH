"""Lists the projects and creates a new one (ADR-007 §2 and §3)."""

import json
import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from llth.memory import Refused, quote, slug
from llth.storage import Storage

FOLDER = "user/projects"
SUBFOLDERS = (
    "notes",
    "documents/originals",
    "documents/converted",
    "documents/outputs",
    "code",
    "outputs",
)


@dataclass(frozen=True)
class Project:
    key: str  # the folder's name
    name: str  # as the user typed it
    kind = 1  # of the change: a new file (ADR-007 §6)

    @property
    def path(self) -> str:
        return f"{FOLDER}/{self.key}/PROJECT.md"

    @property
    def saved(self) -> str:
        return self.path

    @property
    def shown(self) -> dict:
        """What the user sees before approving."""
        return {"path": f"{FOLDER}/{self.key}", "name": self.name}


def is_project(storage: Storage, path: Path) -> bool:
    """True for a folder directly under the projects folder, links followed."""
    return path.is_dir() and path.resolve().parent == storage.root / FOLDER


def read_name(path: Path) -> str:
    """The name in PROJECT.md, else the folder's name."""
    about = path / "PROJECT.md"
    if about.is_file():
        text = about.read_text(encoding="utf-8-sig", errors="replace")
        if found := re.match(r"---\n(?:.*\n)*?name: *(.+)\n", text):
            value = found[1].strip()
            try:
                return str(json.loads(value))
            except ValueError:
                return value  # written by hand without quotes
    return path.name


def list_projects(storage: Storage) -> list[Project]:
    folders = (storage.root / FOLDER).glob("*")
    projects = [
        Project(path.name, read_name(path))
        for path in folders
        if not path.name.startswith(".") and is_project(storage, path)
    ]
    return sorted(projects, key=lambda project: project.name.lower())


def check_project(storage: Storage, key: str) -> None:
    """Raise Refused unless key names a project."""
    if Path(key).name != key or not is_project(storage, storage.root / FOLDER / key):
        raise Refused(f"There is no project {key}.")


def draft(storage: Storage, name: str) -> Project:
    """The project that creating name would make; nothing is written."""
    name = " ".join(name.split())
    if not name:
        raise Refused("A project needs a name.")
    key = slug(name) or "project"
    if (storage.root / FOLDER / key).exists():
        raise Refused(f"There is already a project in {FOLDER}/{key}.")
    return Project(key, name)


def create(storage: Storage, project: Project, today: date) -> None:
    """Make the folders and PROJECT.md, whose body the user writes."""
    for folder in SUBFOLDERS:
        storage.make_folder(f"{FOLDER}/{project.key}/{folder}")
    created = quote(today.isoformat())
    storage.write(
        project.path,
        f"---\nname: {quote(project.name)}\ncreated: {created}\n---\n",
    )
