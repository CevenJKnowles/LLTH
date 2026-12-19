"""Reads the expert files from EXPERTS_DIR."""

from dataclasses import dataclass

from llth.paths import EXPERTS_DIR
from llth.settings import read_strict

EFFORTS = ("default", "minimal", "low", "medium", "high", "xhigh", "max")
SCHEMA = {
    "name": str,
    "order": int,
    "server": str,
    "effort": EFFORTS,
    "max_tokens": int,
    "description": str,
    "instructions": str,
}


@dataclass(frozen=True)
class Expert:
    name: str
    order: int
    server: str
    effort: str
    max_tokens: int
    description: str
    instructions: str


def load_experts() -> dict[str, Expert]:
    """Load the experts from the EXPERTS_DIR."""
    experts = {}
    for path in sorted(EXPERTS_DIR.glob("*.json")):
        experts[path.stem] = Expert(**read_strict(path, SCHEMA))
    return dict(sorted(experts.items(), key=lambda item: item[1].order))
