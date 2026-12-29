"""Checking and running the Python code of a reply (ADR-015)."""

import ast
import asyncio
import subprocess
import tempfile
from functools import cache
from pathlib import Path

PYTHON = "/usr/bin/python3"  # the system's, with the standard library only
TIME_LIMIT = 10  # seconds
MEMORY_LIMIT = 512 * 1024**2
TEMP_LIMIT = 64 * 1024**2
PROCESS_LIMIT = 64
OUTPUT_LIMIT = 10_000  # characters kept


def check_syntax(code: str) -> str:
    """One line saying whether the code parses; nothing is run."""
    try:
        ast.parse(code)
    except SyntaxError as error:
        line = f"line {error.lineno}: " if error.lineno else ""
        return f"Syntax: {line}{error.msg}"
    except (ValueError, RecursionError, MemoryError):
        return "Syntax: could not be checked"
    return "Syntax: OK"


def command(program: Path) -> list[str]:
    """The call that runs program in the sandbox: only what is named exists there."""
    return [
        "/usr/bin/bwrap",
        "--unshare-all",  # no network, and its own processes and users
        "--unshare-user",
        "--disable-userns",
        "--die-with-parent",
        "--new-session",
        *("--ro-bind", "/usr", "/usr"),
        *("--symlink", "usr/bin", "/bin"),
        *("--symlink", "usr/lib", "/lib"),
        *("--symlink", "usr/lib64", "/lib64"),
        *("--proc", "/proc"),
        *("--dev", "/dev"),
        *("--size", str(TEMP_LIMIT), "--tmpfs", "/tmp"),
        *("--ro-bind", str(program), "/program.py"),
        *("--remount-ro", "/dev"),  # /tmp is the only place left to write
        *("--remount-ro", "/"),
        *("--chdir", "/tmp"),
        "--clearenv",
        "/usr/bin/prlimit",
        f"--as={MEMORY_LIMIT}",
        f"--nproc={PROCESS_LIMIT}",
        "--core=0",
        "--",
        *(PYTHON, "-I", "-S", "-u", "-X", "utf8", "/program.py"),
    ]


@cache
def available() -> bool:
    """True when the sandbox starts here; tried once."""
    with tempfile.NamedTemporaryFile(suffix=".py") as empty:
        try:
            probe = subprocess.run(
                command(Path(empty.name)),
                check=False,
                capture_output=True,
                timeout=10,
            )
        except (OSError, subprocess.TimeoutExpired):
            return False
    return probe.returncode == 0


async def run(code: str) -> dict:
    """Run code in the sandbox: how it ended, and what it printed.

    Cancelling the call stops the program.
    """
    with tempfile.TemporaryDirectory() as folder:
        program = Path(folder) / "program.py"
        program.write_text(code, encoding="utf-8", errors="replace")
        process = await asyncio.create_subprocess_exec(
            *command(program),
            stdin=asyncio.subprocess.DEVNULL,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT,
        )
        kept = bytearray()
        room = 4 * OUTPUT_LIMIT  # bytes, enough for that many characters
        dropped = False

        async def drain() -> None:
            nonlocal dropped
            while chunk := await process.stdout.read(65536):
                part = chunk[: room - len(kept)]
                kept.extend(part)
                dropped = dropped or len(part) < len(chunk)
            await process.wait()

        try:
            await asyncio.wait_for(drain(), TIME_LIMIT)
            ended = "finished" if process.returncode == 0 else "failed"
        except TimeoutError:
            ended = "time"
        finally:
            if process.returncode is None:
                process.kill()  # takes every process in the sandbox with it
                await drain()
    text = kept.decode("utf-8", errors="replace")
    cut = dropped or len(text) > OUTPUT_LIMIT
    return {"ended": ended, "output": text[:OUTPUT_LIMIT], "cut": cut}
