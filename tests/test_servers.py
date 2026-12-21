"""Tests for the server settings and for starting llama-server."""

import json
import socket
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from llth import servers
from llth.paths import HOME
from llth.servers import (
    Server,
    ServerSettings,
    load_server_settings,
    port_is_free,
    read_context,
    start_server,
    wait_until_ready,
)

VALID = {
    "version": 1,
    "port": 8080,
    "binary": "$LLTH_HOME/bin/llama-server",
    "servers": {
        "S1": {
            "label": "Test server",
            "load_seconds": 6,
            "args": ["-m", "$LLTH_HOME/model.gguf"],
            "short": "T",
        }
    },
}


@pytest.fixture
def folder(tmp_path, monkeypatch):
    """An empty settings folder, in place of the real one."""
    monkeypatch.setattr(servers, "SETTINGS_DIR", tmp_path)
    return tmp_path


def write(folder, data=VALID):
    (folder / "servers.json").write_text(json.dumps(data), encoding="utf-8")


def free_port() -> int:
    """A port that nothing listens on (nothing else takes it in the next moment)."""
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


@pytest.fixture
def busy_port():
    """A port with a listening socket on it."""
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        sock.listen()
        yield sock.getsockname()[1]


@pytest.fixture
def health():
    """start(*codes) runs a /health server that answers each code once, then the last."""
    running = []

    def start(*codes: int) -> int:
        answers = list(codes)

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(answers.pop(0) if len(answers) > 1 else answers[0])
                self.end_headers()

        server = HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(
            target=server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True
        ).start()
        running.append(server)
        return server.server_port

    yield start
    for server in running:
        server.shutdown()
        server.server_close()


@pytest.fixture
def props():
    """start(body, code) runs a /props server that answers with the body and code."""
    running = []

    def start(body: bytes, code: int = 200) -> int:
        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(code)
                self.end_headers()
                self.wfile.write(body)

        server = HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(
            target=server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True
        ).start()
        running.append(server)
        return server.server_port

    yield start
    for server in running:
        server.shutdown()
        server.server_close()


@pytest.fixture
def live_process():
    """A process that stays alive, standing in for llama-server."""
    process = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
    yield process
    process.kill()
    process.wait()


def settings_for(port: int, binary: str = "", args: tuple[str, ...] = ()):
    server = Server("Test", 1, args, "T")
    return ServerSettings(port, binary, {"S1": server})


def test_a_valid_file_loads(folder):
    write(folder)
    settings = load_server_settings()
    assert settings.port == 8080
    assert settings.servers["S1"].label == "Test server"
    assert settings.servers["S1"].load_seconds == 6
    assert isinstance(settings.servers["S1"].args, tuple)


def test_the_home_variable_is_replaced_by_the_repository_folder(folder):
    write(folder)
    settings = load_server_settings()
    assert settings.binary == f"{HOME}/bin/llama-server"
    assert settings.servers["S1"].args == ("-m", f"{HOME}/model.gguf")


def test_broken_json_names_the_file(folder):
    (folder / "servers.json").write_text("{not json", encoding="utf-8")
    with pytest.raises(ValueError, match=r"servers\.json"):
        load_server_settings()


def test_a_missing_key_names_the_file_and_the_key(folder):
    write(folder, {k: v for k, v in VALID.items() if k != "port"})
    with pytest.raises(ValueError, match=r"servers\.json.*port"):
        load_server_settings()


def test_an_unknown_server_key_names_the_file_and_the_key(folder):
    server = {**VALID["servers"]["S1"], "colour": "red"}
    write(folder, {**VALID, "servers": {"S1": server}})
    with pytest.raises(ValueError, match=r"servers\.json.*colour"):
        load_server_settings()


def test_a_missing_file_names_the_file(folder):
    with pytest.raises(ValueError, match=r"servers\.json: file not found"):
        load_server_settings()


def test_a_wrong_type_names_the_file_and_the_key(folder):
    write(folder, {**VALID, "port": "8080"})
    with pytest.raises(ValueError, match=r"servers\.json: port: must be int"):
        load_server_settings()


def test_a_wrong_argument_list_names_the_server_and_the_position(folder):
    server = {**VALID["servers"]["S1"], "args": ["-m", 5]}
    write(folder, {**VALID, "servers": {"S1": server}})
    with pytest.raises(ValueError, match=r"servers\.json: servers\.S1\.args\[1\]"):
        load_server_settings()


def test_a_port_with_nothing_on_it_is_free():
    assert port_is_free(free_port())


def test_a_port_with_a_listener_is_not_free(busy_port):
    assert not port_is_free(busy_port)


def test_a_taken_port_is_refused_and_nothing_starts(busy_port):
    with pytest.raises(RuntimeError, match="already in use"):
        start_server(settings_for(busy_port), "S1")


def test_the_command_line_is_the_arguments_then_host_and_port(tmp_path):
    out = tmp_path / "argv.json"
    code = f"import json, sys; open({str(out)!r}, 'w').write(json.dumps(sys.argv[1:]))"
    port = free_port()
    settings = settings_for(port, sys.executable, ("-c", code, "--flag"))
    start_server(settings, "S1").wait(timeout=10)
    expected = ["--flag", "--host", "127.0.0.1", "--port", str(port)]
    assert json.loads(out.read_text(encoding="utf-8")) == expected


def test_ready_when_health_answers_200(health, live_process):
    wait_until_ready(settings_for(health(200)), live_process, timeout=5)


def test_it_keeps_waiting_while_health_answers_503(health, live_process):
    wait_until_ready(settings_for(health(503, 200)), live_process, timeout=5)


def test_it_fails_when_the_process_has_ended():
    ended = subprocess.Popen([sys.executable, "-c", "pass"])
    ended.wait()
    with pytest.raises(RuntimeError, match="ended before it was ready"):
        wait_until_ready(settings_for(free_port()), ended, timeout=5)


def test_it_times_out_when_nothing_answers(live_process):
    with pytest.raises(TimeoutError):
        wait_until_ready(settings_for(free_port()), live_process, timeout=0.6)


def test_the_context_size_is_read_from_the_generation_settings(props):
    body = json.dumps({"n_ctx": 1, "default_generation_settings": {"n_ctx": 34816}})
    assert read_context(settings_for(props(body.encode()))) == 34816


@pytest.mark.parametrize(
    ("body", "code"),
    [
        (b'{"default_generation_settings": {}}', 200),
        (b"<html>not json</html>", 200),
        (b"{}", 500),
    ],
    ids=["no field", "not json", "error status"],
)
def test_a_missing_context_size_is_a_runtime_error(props, body, code):
    with pytest.raises(RuntimeError, match="did not report its context size"):
        read_context(settings_for(props(body, code)))


def test_a_closed_port_is_a_runtime_error():
    with pytest.raises(RuntimeError, match="did not report its context size"):
        read_context(settings_for(free_port()))
