"""Checking the Python code of a reply (ADR-015)."""

import ast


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
