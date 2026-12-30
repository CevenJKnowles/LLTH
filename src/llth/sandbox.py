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

# Runs the block, then the expert's tests, and reports on every test itself, so that
# a test that is written but never called cannot pass unseen.
RUNNER = """\
import asyncio as _asyncio, inspect as _inspect, linecache as _linecache
import sys as _sys, unittest as _unittest

_sys.modules["tested"] = _sys.modules["__main__"]
__name__ = "tested"  # so that the block's own main part does not run


def _part(name, source):
    _linecache.cache[name] = (len(source), None, source.splitlines(True), name)
    try:
        exec(compile(source, name, "exec"), globals())
    except SystemExit:
        print(f"{name} ended the program before the tests could report.")
        _sys.exit(1)


class _Case(_unittest.FunctionTestCase):
    def __str__(self):
        return self._testFunc.__name__  # not the class unittest wraps it in


_part("code.py", _CODE)
_before = dict(globals())
_part("tests.py", _TESTS)
_suite = _unittest.TestSuite()
for _name, _value in list(globals().items()):
    if _before.get(_name) is _value:
        continue
    if isinstance(_value, type) and issubclass(_value, _unittest.TestCase):
        if _value is not _unittest.TestCase:
            _suite.addTests(_unittest.defaultTestLoader.loadTestsFromTestCase(_value))
    elif _name.startswith("test") and _inspect.isfunction(_value):
        if _inspect.iscoroutinefunction(_value):
            _value = lambda run=_value: _asyncio.run(run())
            _value.__name__ = _name
        _suite.addTest(_Case(_value))
if not _suite.countTestCases():
    print("No tests were found.")
    _sys.exit(1)
_runner = _unittest.TextTestRunner(stream=_sys.stdout, verbosity=2)
_sys.exit(not _runner.run(_suite).wasSuccessful())
"""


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


def test_request(code: str) -> str:
    """What the expert is asked, to get tests for a block."""
    return (
        "Write tests for the Python code below. Your tests are added after the code "
        "and run with it, so use its names directly: do not import the code and do "
        "not repeat it. Write each test as a function whose name starts with test_ "
        "and checks with plain assert, and do not call the test functions. Use only "
        "the standard library, with no input, files or network. Reply with one "
        f"python code block and nothing else.\n\n```python\n{code}\n```"
    )


def test_program(code: str, tests: str) -> str:
    """One program that runs the block and then its tests."""
    return f"_CODE = {code!r}\n_TESTS = {tests!r}\n{RUNNER}"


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
