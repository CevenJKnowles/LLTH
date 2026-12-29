"""Reads the expert files and builds what an expert is told (ADR-005 §3)."""

from dataclasses import dataclass

from llth.paths import EXPERTS_DIR, USER_EXPERTS_DIR
from llth.settings import read_strict

EFFORTS = ("default", "minimal", "low", "medium", "high", "xhigh", "max")
SPELLING_LINES = {
    "british": "Write British English.",
    "american": "Write American English.",
    "both": "Match the spelling of the user's text.",
}
CODE_SPELLING_LINE = "Write code in American English."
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
    """Load LLTH's experts and the user's; a user file replaces one of the same name."""
    experts = {}
    for folder in (EXPERTS_DIR, USER_EXPERTS_DIR):
        for path in sorted(folder.glob("*.json")):
            experts[path.stem] = Expert(**read_strict(path, SCHEMA))
    return dict(sorted(experts.items(), key=lambda item: item[1].order))


def load_identity() -> str:
    """The text that tells every expert who it is."""
    return (EXPERTS_DIR / "identity.txt").read_text(encoding="utf-8").strip()


def system_message(
    identity: str, spelling: str, instructions: str, start_block: str = ""
) -> str:
    """The identity text, the spelling lines, the instructions and the start block."""
    spelling_lines = f"{SPELLING_LINES[spelling]} {CODE_SPELLING_LINE}"
    return "\n\n".join(
        part for part in (identity, spelling_lines, instructions, start_block) if part
    )
