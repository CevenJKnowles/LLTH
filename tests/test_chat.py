"""Tests for the reply stream, against a fake llama-server that replays real chunks."""

import asyncio
import json
import socket
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

from llth.chat import stream_reply
from llth.experts import Expert
from llth.servers import ServerSettings

RECORDED = Path(__file__).parents[1] / "benchmarks" / "quality" / "first-run"
EXPERT = Expert(
    name="Test",
    order=1,
    server="S1",
    effort="low",
    max_tokens=123,
    description="",
    instructions="",
)
QUESTION = [{"role": "user", "content": "Hello"}]


class FakeLlama:
    """A llama-server on a spare port that answers every chat with fixed lines."""

    def __init__(self) -> None:
        self.lines: list[str] = []
        self.received: list[dict] = []
        self.status = 200
        self.truncate = False  # promise more bytes than are sent, then hang up
        owner = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                length = int(self.headers["Content-Length"])
                owner.received.append(json.loads(self.rfile.read(length)))
                self.send_response(owner.status)
                self.send_header("Content-Type", "text/event-stream")
                if owner.truncate:
                    self.send_header("Content-Length", "100000")
                self.end_headers()
                for line in owner.lines:
                    self.wfile.write(f"{line}\n\n".encode())

        self.server = HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(
            target=self.server.serve_forever,
            kwargs={"poll_interval": 0.05},
            daemon=True,
        ).start()

    def reply(self, lines: list[str]) -> list[dict]:
        """Replay the lines and return the events that stream_reply yields."""
        self.lines = lines
        settings = ServerSettings(self.server.server_port, "", {})

        async def collect() -> list[dict]:
            return [e async for e in stream_reply(settings, EXPERT, QUESTION)]

        return asyncio.run(collect())


@pytest.fixture
def llama():
    fake = FakeLlama()
    yield fake
    fake.server.shutdown()
    fake.server.server_close()


def recorded(name: str) -> list[str]:
    """The lines of a stream recorded from the real server."""
    return (RECORDED / name).read_text(encoding="utf-8").splitlines()


def joined(events: list[dict], kind: str) -> str:
    """The pieces of one kind of event, joined into one string."""
    return "".join(event[kind] for event in events if kind in event)


def chunk(**delta) -> str:
    """A stream line with one delta; finish_reason is passed as a delta key."""
    finish = delta.pop("finish_reason", None)
    choice = {"index": 0, "delta": delta, "finish_reason": finish}
    return "data: " + json.dumps({"choices": [choice]})


def test_a_recorded_reply_gives_text_finish_and_usage(llama):
    events = llama.reply(recorded("3_chunks_writing.ndjson"))
    assert events[-1] == {
        "usage": {
            "prompt_tokens": 23,
            "completion_tokens": 4,
            "tokens_per_second": 59.51790496974507,
        }
    }
    assert events[-2] == {"finish": "stop"}
    assert joined(events, "text") == "Paris."


def test_recorded_reasoning_comes_before_the_answer(llama):
    events = llama.reply(recorded("3_chunks_think.ndjson"))
    kinds = [next(iter(event)) for event in events]
    assert kinds[0] == "reasoning"
    assert kinds[-2:] == ["finish", "usage"]
    assert kinds.index("text") > max(i for i, k in enumerate(kinds) if k == "reasoning")
    assert joined(events, "text") == "408"


def test_an_answer_left_in_the_reasoning_is_recovered(llama):
    # Built, not recorded: the marker arrives split across two reasoning chunks.
    lines = [
        chunk(reasoning_content="Work it out. </ifm"),
        chunk(reasoning_content="|think>The answer is 408."),
        chunk(finish_reason="stop"),
        "data: [DONE]",
    ]
    events = llama.reply(lines)
    assert joined(events, "text") == "The answer is 408."
    assert joined(events, "reasoning") == "Work it out. "


def test_a_stop_at_the_length_limit_is_reported(llama):
    events = llama.reply([chunk(content="Cut"), chunk(finish_reason="length")])
    assert events == [{"text": "Cut"}, {"finish": "length"}]


def test_the_request_carries_the_experts_effort_and_limit(llama):
    llama.reply(recorded("3_chunks_writing.ndjson"))
    body = llama.received[0]
    assert body["reasoning_effort"] == "low"
    assert body["max_tokens"] == 123
    assert body["messages"] == QUESTION


def test_usage_without_timings_has_no_speed(llama):
    usage = {"prompt_tokens": 5, "completion_tokens": 2}
    events = llama.reply(['data: {"choices": [], "usage": ' + json.dumps(usage) + "}"])
    assert events == [{"usage": {**usage, "tokens_per_second": None}}]


def test_a_server_error_ends_the_stream_with_an_error(llama):
    llama.status = 500
    assert llama.reply([]) == [{"error": "The model server answered 500."}]


def test_a_cut_stream_keeps_the_text_and_ends_with_an_error(llama):
    llama.truncate = True
    events = llama.reply([chunk(content="Par")])
    assert events == [
        {"text": "Par"},
        {"error": "The model server stopped answering."},
    ]


def test_a_server_that_is_gone_gives_an_error():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    settings = ServerSettings(port, "", {})

    async def collect() -> list[dict]:
        return [e async for e in stream_reply(settings, EXPERT, QUESTION)]

    assert asyncio.run(collect()) == [{"error": "The model server stopped answering."}]
