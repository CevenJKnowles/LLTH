"""Tests for the reasoning and answer splitter."""

import pytest

from llth.thinking import MARKER, Splitter


def run(pieces: list[str]) -> tuple[str, str]:
    """Feed the pieces to a Splitter; return (reasoning, answer) as strings."""
    splitter = Splitter()
    events = [event for piece in pieces for event in splitter.feed(piece)]
    events += splitter.finish()
    reasoning = "".join(event["reasoning"] for event in events if "reasoning" in event)
    answer = "".join(event["text"] for event in events if "text" in event)
    return reasoning, answer


def test_without_a_marker_everything_is_reasoning():
    assert run(["I am ", "thinking."]) == ("I am thinking.", "")


def test_text_after_the_marker_is_the_answer():
    assert run([f"Working.{MARKER}408"]) == ("Working.", "408")


@pytest.mark.parametrize("cut", range(len(MARKER) + 1))
def test_a_marker_split_at_any_position_is_found(cut):
    text = f"Working.{MARKER}408"
    position = len("Working.") + cut
    assert run([text[:position], text[position:]]) == ("Working.", "408")


def test_every_piece_after_the_marker_is_the_answer():
    assert run([f"Working.{MARKER}", "The ", "answer ", "is 408."]) == (
        "Working.",
        "The answer is 408.",
    )


def test_a_partial_marker_at_the_end_is_released_as_reasoning():
    assert run(["Working. </ifm"]) == ("Working. </ifm", "")
