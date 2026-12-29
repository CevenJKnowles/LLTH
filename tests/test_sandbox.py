import pytest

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
