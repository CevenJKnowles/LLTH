"""Creates what is missing in the data folder (ADR-007 §2)."""

import json
from pathlib import Path

from llth.settings import VERSION

FOLDERS = (
    "LLTH/experts",
    "LLTH/memory",
    "LLTH/sessions",
    "LLTH/handoffs",
    "LLTH/settings",
    "LLTH/run",
    "LLTH/trash",
    "LLTH/logs",
    "user/preferences/templates",
    "user/projects",
    "user/documents/originals",
    "user/documents/converted",
    "user/documents/outputs",
    "user/code",
)
PREFERENCES = ("about-me.md", "style.md", "defaults.md")

APP = {
    "port": 8765,
    "ocr_model": "best",
    "spelling": "british",
    "confirm_reach": {"memory": "new", "documents": "new"},
}

# The servers of ADR-005 §4
MODELS = "$LLTH_HOME/models/IFM"
COMMON = "-np 1 -fa on -cram 0 -c 34816 -ngl 99"
CACHE = "-ctk q4_0 -ctv q4_0"
SMALL = f"{MODELS}/K2-Horizon-3.7B-GGUF/K2-Horizon-4B-Q5_K_M.gguf"
LARGE = f"{MODELS}/K2-Horizon-MoVA-36B-A4B-GGUF/K2-Horizon-MoVA-36B-A4B-Q4_K_M.gguf"
SERVERS = {
    "port": 8080,
    "binary": "$LLTH_HOME/tools/llama.cpp/llama-server",
    "servers": {
        "S1": {
            "label": "K2 Horizon 3.7B (steward)",
            "load_seconds": 6,
            "args": ["-m", SMALL, *f"{COMMON} {CACHE}".split()],
            "short": "3.7B",
        },
        "S2": {
            "label": "K2 Horizon MoVA 36B-A4B (specialist)",
            "load_seconds": 14,
            "args": [
                "-m",
                LARGE,
                *f"{COMMON} -ncmoe 46 -ot attn_v_exps=CPU {CACHE}".split(),
            ],
            "short": "MoVA",
        },
    },
}


def create_missing(root: Path) -> list[str]:
    """Create the missing folders and files under root; return the new files.

    A file that exists is never changed.
    """
    for folder in FOLDERS:
        (root / folder).mkdir(parents=True, exist_ok=True)
    files = {f"user/preferences/{name}": "" for name in PREFERENCES}
    for name, data in (("app.json", APP), ("servers.json", SERVERS)):
        text = json.dumps({"version": VERSION, **data}, indent=2) + "\n"
        files[f"LLTH/settings/{name}"] = text
    created = []
    for name, text in files.items():
        path = root / name
        if not path.exists():
            path.write_text(text, encoding="utf-8")
            created.append(name)
    return created
