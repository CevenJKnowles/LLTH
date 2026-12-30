import asyncio
import subprocess
import sys

import pytest

from llth import sandbox
from llth.sandbox import check_syntax


def test_code_that_parses():
    assert check_syntax("def f():\n    return 1\n") == "Syntax: OK"
    assert check_syntax("") == "Syntax: OK"


@pytest.mark.parametrize(
    ("code", "line"),
    [("x = 1\ny = (\n", "Syntax: line 2: "), ("def f():\nreturn", "Syntax: line 2: ")],
)
def test_an_error_names_its_line(code, line):
    assert check_syntax(code).startswith(line)


def test_checking_runs_nothing(tmp_path):
    target = tmp_path / "written"
    assert check_syntax(f"open({str(target)!r}, 'w')") == "Syntax: OK"
    assert not target.exists()


@pytest.mark.parametrize("code", ["x = '\0'", "-" * 100_000 + "1"])
def test_code_the_parser_cannot_take_gives_a_line(code):
    assert check_syntax(code).startswith("Syntax: ")


needs_sandbox = pytest.mark.skipif(
    not sandbox.available(), reason="the sandbox cannot start here"
)


def run(code):
    return asyncio.run(sandbox.run(code))


@needs_sandbox
def test_a_run_returns_the_output_and_how_it_ended():
    assert run("print('héllo')") == {
        "ended": "finished",
        "output": "héllo\n",
        "cut": False,
    }
    failed = run("import sys\nprint('out')\nprint('err', file=sys.stderr)\n1 / 0")
    assert failed["ended"] == "failed"
    assert failed["output"].startswith("out\nerr\n")
    assert 'File "/program.py", line 4' in failed["output"]
    assert "ZeroDivisionError" in failed["output"]


@needs_sandbox
def test_the_program_sees_none_of_the_users_files_or_network(tmp_path):
    secret = tmp_path / "secret"
    secret.write_text("private")
    result = run(f"""
import os, socket, sys
print(os.path.exists({str(secret)!r}), os.path.exists("/home"), os.path.exists("/etc"))
print(sorted(set(os.environ) - {{"LC_CTYPE", "PWD"}}))
print(any("site-packages" in part for part in sys.path))
try:
    socket.create_connection(("1.1.1.1", 53), 2)
except OSError:
    print("no network")
""")
    assert result["output"] == "False False False\n[]\nFalse\nno network\n"


@needs_sandbox
def test_only_the_temporary_folder_can_be_written():
    result = run("""
for path in ("/x", "/dev/x", "/dev/shm/x", "/usr/x", "/program.py", "/tmp/x"):
    try:
        open(path, "w").write("x")
        print("wrote", path)
    except OSError:
        pass
open("/dev/null", "w").write("x")
import os
big = os.open("big", os.O_WRONLY | os.O_CREAT)
try:
    for _ in range(100):
        os.write(big, bytes(1024 * 1024))
except OSError:
    print("full", os.fstat(big).st_size <= 64 * 1024 * 1024)
""")
    assert result["output"] == "wrote /tmp/x\nfull True\n"


@needs_sandbox
def test_memory_and_processes_are_limited():
    assert "MemoryError" in run("bytearray(600 * 1024 * 1024)")["output"]
    result = run("""
import os
started = 0
try:
    for _ in range(100):
        os.posix_spawn("/usr/bin/sleep", ["sleep", "1"], {})
        started += 1
except OSError:
    print(started < 64)
""")
    assert result["output"] == "True\n"


@needs_sandbox
def test_a_run_is_stopped_at_the_time_limit(monkeypatch):
    monkeypatch.setattr(sandbox, "TIME_LIMIT", 1)
    result = run("print('before')\nwhile True: pass")
    assert result == {"ended": "time", "output": "before\n", "cut": False}


@needs_sandbox
def test_output_is_cut_and_a_flood_still_ends(monkeypatch):
    result = run("print('é' * 30_000)")
    assert result["output"] == "é" * 10_000
    assert result["cut"] is True
    monkeypatch.setattr(sandbox, "TIME_LIMIT", 1)
    flood = run("while True: print('x' * 1000)")
    assert (flood["ended"], len(flood["output"])) == ("time", 10_000)


@needs_sandbox
def test_cancelling_a_run_stops_the_program():
    marker = "47.0613"

    async def cancel():
        code = f"import subprocess\nsubprocess.run(['/usr/bin/sleep', '{marker}'])"
        task = asyncio.create_task(sandbox.run(code))
        await asyncio.sleep(0.5)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task

    asyncio.run(cancel())
    left = subprocess.run(["pgrep", "-fx", f"/usr/bin/sleep {marker}"], check=False)
    assert left.returncode == 1


def run_here(tests, code="def add(a, b):\n    return a + b\n"):
    """The test program run by this Python: its output and whether it passed."""
    program = sandbox.test_program(code, tests)
    done = subprocess.run(
        [sys.executable, "-I", "-c", program],
        check=False,
        capture_output=True,
        text=True,
    )
    return done.stdout + done.stderr, done.returncode == 0


def test_every_test_runs_without_being_called():
    output, passed = run_here(
        "def test_good():\n    assert add(1, 2) == 3\n"
        "def test_bad():\n    assert add(1, 2) == 4\n"
    )
    assert not passed
    assert "test_good ... ok" in output
    assert "test_bad ... FAIL" in output
    assert "Ran 2 tests" in output
    assert 'File "tests.py", line 4' in output
    assert "assert add(1, 2) == 4" in output


def test_classes_and_async_tests_run_too():
    output, passed = run_here(
        "import unittest\n"
        "class Case(unittest.TestCase):\n"
        "    def test_add(self):\n        self.assertEqual(add(1, 1), 2)\n"
        "async def test_later():\n    assert False\n"
    )
    assert not passed
    assert "Ran 2 tests" in output


@pytest.mark.parametrize(
    ("tests", "said"),
    [
        ("x = 1", "No tests were found."),
        ("def check():\n    pass", "No tests were found."),
        ("raise SystemExit(0)", "ended the program"),
        ("def test_x(:\n", "SyntaxError"),
    ],
)
def test_nothing_tested_is_never_a_pass(tests, said):
    output, passed = run_here(tests)
    assert said in output
    assert not passed


def test_the_blocks_main_part_does_not_run_and_future_imports_work():
    code = (
        "from __future__ import annotations\n"
        "from dataclasses import dataclass\n"
        "@dataclass\nclass P:\n    x: int\n"
        "if __name__ == '__main__':\n    raise SystemExit('main ran')\n"
    )
    output, passed = run_here("def test_p():\n    assert P(1).x == 1\n", code)
    assert passed, output


def test_a_test_function_of_the_block_is_not_taken_for_a_test():
    code = "def test_connection(host):\n    return host\n"
    output, passed = run_here("def test_it():\n    assert test_connection(1)\n", code)
    assert passed, output
    assert "Ran 1 test" in output


@needs_sandbox
def test_tests_run_in_the_sandbox():
    result = run(sandbox.test_program("ONE = 1", "def test_one():\n    assert ONE"))
    assert result["ended"] == "finished"
    assert "OK" in result["output"]
