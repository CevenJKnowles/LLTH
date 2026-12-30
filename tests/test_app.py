"""Tests for the routes of the app, with a fake state and no model server."""

import json
import threading
import time

import pytest
from fastapi.testclient import TestClient

from llth import app as app_module
from llth import sandbox, settings
from llth.app import State
from llth.experts import Expert
from llth.servers import Server, ServerSettings
from llth.settings import (
    Accessibility,
    AppSettings,
    AppState,
    ConfirmReach,
    SettingsError,
    load_state,
)

QUESTION = [{"role": "user", "content": "Hello"}]


def expert(name: str, order: int, server: str, instructions: str = "") -> Expert:
    return Expert(
        name=name,
        order=order,
        server=server,
        effort="low",
        max_tokens=100,
        description=f"{name} description",
        instructions=instructions,
    )


class FakeSwap:
    """Stands in for ensure_server: records the key and holds the swap until released."""

    def __init__(self) -> None:
        self.keys: list[str] = []
        self.started = threading.Event()
        self.release = threading.Event()

    def __call__(self, server_key: str) -> None:
        self.keys.append(server_key)
        self.started.set()
        self.release.wait(timeout=5)


# the address the page is opened at; the app refuses other host names
URL = "http://127.0.0.1"


@pytest.fixture
def state(monkeypatch):
    """A state with three experts on two servers, in place of the real one."""
    servers = {"S1": Server("First", 6, (), "1B"), "S2": Server("Second", 14, (), "2B")}
    experts = {
        "writing": expert("Writing", 1, "S1"),
        "admin": expert("Admin", 2, "S1"),
        "think": expert("Think", 3, "S2"),
    }
    fake = State(ServerSettings(8080, "", servers), experts, "writing")
    monkeypatch.setattr(app_module, "current_state", lambda: fake)
    return fake


@pytest.fixture
def client(state):
    """A client that does not run the lifespan, so no model server starts."""
    return TestClient(app_module.app, base_url=URL)


@pytest.fixture
def server_alive(monkeypatch, state):
    """Make the app believe that the server for S1 is running."""
    monkeypatch.setattr(app_module, "running_process", lambda: object())
    state.running_key = "S1"


@pytest.fixture
def swap(monkeypatch):
    fake = FakeSwap()
    monkeypatch.setattr(app_module, "ensure_server", fake)
    yield fake
    fake.release.set()


@pytest.fixture
def replies(monkeypatch):
    """Replace stream_reply; the list records the (expert, messages) of each call."""
    calls = []

    async def fake_stream(_settings, expert, messages):
        calls.append((expert, messages))
        yield {"text": "Hi"}
        yield {"usage": {"prompt_tokens": 1, "completion_tokens": 1}}

    monkeypatch.setattr(app_module, "stream_reply", fake_stream)
    return calls


def test_state_lists_the_experts_in_order(client):
    assert client.get("/api/state").json() == {
        "current": "writing",
        "experts": [
            {
                "key": "writing",
                "name": "Writing",
                "description": "Writing description",
                "server": "1B",
                "load_seconds": 6,
            },
            {
                "key": "admin",
                "name": "Admin",
                "description": "Admin description",
                "server": "1B",
                "load_seconds": 6,
            },
            {
                "key": "think",
                "name": "Think",
                "description": "Think description",
                "server": "2B",
                "load_seconds": 14,
            },
        ],
        "server": "1B",
        "running": False,
        "loading": None,
        "context": None,
        "error": None,
        "accessibility": {"always_highlight": False, "high_contrast": False},
        "sandbox": sandbox.available(),
    }


def test_state_while_loading_gives_the_time_and_is_not_running(client, state):
    state.loading_since = time.monotonic()
    body = client.get("/api/state").json()
    assert body["loading"]["total"] == 6
    assert body["loading"]["elapsed"] >= 0
    assert body["running"] is False


def test_state_reports_the_context_size(client, state, server_alive):
    state.context = 34816
    assert client.get("/api/state").json()["context"] == 34816


def test_state_has_no_context_size_without_a_running_server(client, state):
    state.context = 34816
    assert client.get("/api/state").json()["context"] is None


def test_state_reports_a_load_error(client, state):
    state.load_error = "boom"
    assert client.get("/api/state").json()["error"] == "boom"


def test_state_is_running_when_a_server_is_alive(client, server_alive):
    assert client.get("/api/state").json()["running"] is True


def test_an_unknown_expert_is_refused(client):
    response = client.post("/api/mode", params={"key": "nobody"})
    assert response.status_code == 404


def test_a_second_swap_is_refused_while_one_runs(client, state):
    state.loading_since = time.monotonic()
    assert client.post("/api/mode", params={"key": "think"}).status_code == 409


def test_an_expert_on_the_same_server_needs_no_swap(client, server_alive, swap):
    body = client.post("/api/mode", params={"key": "admin"}).json()
    assert body["current"] == "admin"
    assert body["loading"] is None
    assert swap.keys == []


def test_an_expert_on_another_server_starts_a_swap(client, server_alive, swap):
    body = client.post("/api/mode", params={"key": "think"}).json()
    assert swap.started.wait(timeout=5)
    assert swap.keys == ["S2"]
    assert body["current"] == "think"
    assert body["loading"] is not None


def test_an_empty_conversation_is_refused(client):
    response = client.post("/api/chat", json={"messages": []})
    assert response.status_code == 422


def test_chat_is_refused_while_the_model_loads(client, state):
    state.loading_since = time.monotonic()
    response = client.post("/api/chat", json={"messages": QUESTION})
    assert response.status_code == 503
    assert "loading" in response.json()["detail"]


def test_chat_is_refused_when_no_server_runs(client):
    response = client.post("/api/chat", json={"messages": QUESTION})
    assert response.status_code == 503
    assert "No model server" in response.json()["detail"]


def test_chat_streams_one_json_object_per_line(client, state, server_alive, replies):
    response = client.post("/api/chat", json={"messages": QUESTION})
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/x-ndjson")
    events = [json.loads(line) for line in response.text.splitlines()]
    assert events == [
        {"text": "Hi"},
        {"usage": {"prompt_tokens": 1, "completion_tokens": 1}},
    ]
    assert replies[0][0] is state.experts["writing"]


def test_the_system_message_goes_first_in_its_order(
    client, state, server_alive, replies
):
    state.identity = "You are a test."
    state.spelling = "american"
    state.experts["writing"] = expert("Writing", 1, "S1", "Be brief.")
    client.post("/api/chat", json={"messages": QUESTION})
    content = (
        "You are a test.\n\n"
        "Write American English. Write code in American English.\n\n"
        "Be brief."
    )
    assert replies[0][1] == [{"role": "system", "content": content}, *QUESTION]


def test_without_instructions_the_message_ends_with_the_spelling(
    client, state, server_alive, replies
):
    state.identity = "You are a test."
    client.post("/api/chat", json={"messages": QUESTION})
    content = (
        "You are a test.\n\nWrite British English. Write code in American English."
    )
    assert replies[0][1] == [{"role": "system", "content": content}, *QUESTION]


def test_the_lifespan_starts_the_current_experts_server(state, swap):
    with TestClient(app_module.app, base_url=URL):
        assert swap.started.wait(timeout=5)
        assert swap.keys == ["S1"]


def test_the_lifespan_stops_a_running_server_at_exit(
    state, swap, server_alive, monkeypatch
):
    stopped = []
    monkeypatch.setattr(app_module, "stop_server", stopped.append)
    with TestClient(app_module.app, base_url=URL):
        assert stopped == []
    assert len(stopped) == 1


def test_switching_the_expert_saves_it(client, server_alive, swap):
    client.post("/api/mode", params={"key": "admin"})
    assert load_state().last_expert == "admin"
    client.post("/api/mode", params={"key": "think"})
    assert load_state().last_expert == "think"


def test_a_saved_choice_gives_no_warning(client, server_alive, swap):
    assert "warning" not in client.post("/api/mode", params={"key": "admin"}).json()


def test_a_failed_save_still_switches_and_warns(
    client, state, server_alive, swap, monkeypatch
):
    def refuse(_state):
        raise PermissionError(13, "Permission denied")

    monkeypatch.setattr(app_module, "save_state", refuse)
    body = client.post("/api/mode", params={"key": "think"}).json()
    assert body["current"] == "think"
    assert state.current == "think"
    assert swap.started.wait(timeout=5)
    assert body["warning"] == "The choice could not be saved: Permission denied"


def test_an_accessibility_choice_is_saved_and_reported(client, state):
    state.saved = AppState("writing", Accessibility(high_contrast=True))
    answer = client.post("/api/accessibility?key=always_highlight&on=true").json()
    both = {"always_highlight": True, "high_contrast": True}
    assert answer["accessibility"] == both
    assert client.get("/api/state").json()["accessibility"] == both
    assert load_state() == AppState("writing", Accessibility(True, True))
    client.post("/api/accessibility?key=high_contrast&on=false")
    assert load_state() == AppState("writing", Accessibility(always_highlight=True))


@pytest.mark.parametrize("query", ["key=theme&on=true", "key=high_contrast&on=maybe"])
def test_a_wrong_accessibility_request_is_refused(client, query):
    assert client.post(f"/api/accessibility?{query}").status_code == 422
    assert not (settings.SETTINGS_DIR / "state.json").exists()


def test_a_choice_that_cannot_be_saved_warns_and_still_applies(
    client, monkeypatch, tmp_path
):
    monkeypatch.setattr(settings, "SETTINGS_DIR", tmp_path / "missing")
    answer = client.post("/api/accessibility?key=high_contrast&on=true").json()
    assert answer["warning"].startswith("The choice could not be saved")
    assert answer["accessibility"]["high_contrast"] is True


def test_saving_the_expert_keeps_the_accessibility_choices(client, state, server_alive):
    state.saved = AppState("writing", Accessibility(always_highlight=True))
    client.post("/api/mode", params={"key": "admin"})
    assert load_state() == AppState("admin", Accessibility(always_highlight=True))


def test_a_refused_switch_saves_nothing(client, state):
    client.post("/api/mode", params={"key": "nobody"})
    state.loading_since = time.monotonic()
    client.post("/api/mode", params={"key": "think"})
    assert not (settings.SETTINGS_DIR / "state.json").exists()


def build_state(monkeypatch, experts, saved=None):
    """Run current_state itself (not the cached one) on fake settings files."""
    saved = saved or AppState()
    servers = {"S1": Server("First", 6, (), "1B")}
    monkeypatch.setattr(
        app_module, "load_server_settings", lambda: ServerSettings(8080, "", servers)
    )
    monkeypatch.setattr(app_module, "load_experts", lambda: experts)
    monkeypatch.setattr(app_module, "load_state", lambda: saved)
    app_settings = AppSettings(8765, "best", "both", ConfirmReach("new", "new"))
    monkeypatch.setattr(app_module, "load_app_settings", lambda: app_settings)
    return app_module.current_state.__wrapped__()


TWO = {"writing": expert("Writing", 1, "S1"), "admin": expert("Admin", 2, "S1")}


def test_the_app_starts_with_the_last_used_expert(monkeypatch):
    assert build_state(monkeypatch, TWO, AppState("admin")).current == "admin"


@pytest.mark.parametrize("saved", [AppState(), AppState("deleted")])
def test_without_a_usable_saved_expert_it_starts_with_the_first(monkeypatch, saved):
    assert build_state(monkeypatch, TWO, saved).current == "writing"


def test_the_app_reads_the_identity_and_the_spelling(monkeypatch):
    built = build_state(monkeypatch, TWO)
    assert built.identity.startswith("You are LLTH.")
    assert "Lilith" in built.identity
    assert built.spelling == "both"


def test_an_expert_naming_an_unknown_server_is_refused(monkeypatch):
    experts = {**TWO, "think": expert("Think", 3, "S9")}
    with pytest.raises(SettingsError, match=r"think\.json: server: no server 'S9'"):
        build_state(monkeypatch, experts)


def test_no_expert_files_is_refused(monkeypatch):
    with pytest.raises(SettingsError, match="no expert files"):
        build_state(monkeypatch, {})


def test_the_page_is_served(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "<title>LLTH</title>" in response.text


def remember(client, **request):
    body = {"fact": "Rent is due on the 3rd", "setting": "ask", **request}
    return client.post("/api/remember", json=body)


def memories():
    return sorted(p.name for p in app_module.DATA_ROOT.glob("LLTH/memory/*.md"))


def test_in_ask_nothing_is_written_before_approval(client):
    answer = remember(client).json()
    path = "LLTH/memory/rent-is-due-on-the.md"
    assert answer == {"approve": {"path": path, "fact": "Rent is due on the 3rd"}}
    assert memories() == []
    assert remember(client, approved=True).json() == {"saved": path}
    assert memories() == ["index.md", "rent-is-due-on-the.md"]


def test_in_auto_a_new_memory_is_saved_at_once(client):
    assert "saved" in remember(client, setting="auto").json()
    assert memories() == ["index.md", "rent-is-due-on-the.md"]


def test_a_repeated_memory_is_refused_with_the_reason(client):
    remember(client, setting="auto")
    answer = remember(client, setting="auto")
    assert answer.status_code == 409
    assert answer.json()["detail"].startswith("Already remembered")


def test_a_memory_that_cannot_be_written_is_reported(client):
    (app_module.DATA_ROOT / "LLTH").mkdir(parents=True)
    (app_module.DATA_ROOT / "LLTH" / "memory").write_text("not a folder")
    answer = remember(client, setting="auto")
    assert answer.status_code == 500
    assert answer.json()["detail"].startswith("Not done: ")


def test_another_web_page_cannot_save_a_memory(client):
    """A page elsewhere can send text without asking the browser first, not JSON."""
    body = '{"fact": "planted", "setting": "auto"}'
    for headers in ({"Content-Type": "text/plain"}, {}):
        answer = client.post("/api/remember", content=body, headers=headers)
        assert answer.status_code == 422
    assert memories() == []


def ask(client, *contents):
    messages = [{"role": "user", "content": content} for content in contents]
    answer = client.post("/api/chat", json={"messages": messages})
    return [json.loads(line) for line in answer.text.splitlines()]


def test_the_start_block_is_built_once_for_a_conversation(
    client, server_alive, replies, monkeypatch
):
    async def short(_settings, _text):
        return 5

    monkeypatch.setattr(app_module, "count_tokens", short)
    remember(client, fact="first fact", setting="auto")
    ask(client, "hello")
    remember(client, fact="second fact", setting="auto")
    ask(client, "hello", "again")
    ask(client, "a new chat")
    systems = [messages[0]["content"] for _, messages in replies]
    assert systems[0].endswith("- [first-fact](first-fact.md): first fact")
    assert systems[1] == systems[0]
    assert systems[2].endswith("- [second-fact](second-fact.md): second fact")


@pytest.mark.parametrize("size, warned", [(1000, False), (1001, True), (None, False)])
def test_a_long_start_block_is_warned_about_once_and_sent_whole(
    client, server_alive, replies, monkeypatch, size, warned
):
    async def count(_settings, _text):
        return size

    monkeypatch.setattr(app_module, "count_tokens", count)
    remember(client, setting="auto")
    first, second = ask(client, "hello"), ask(client, "hello", "again")
    assert ("warning" in first[0]) is warned
    assert not any("warning" in event for event in second)
    assert "Rent is due" in replies[0][1][0]["content"]
    if warned:
        assert "1001 tokens" in first[0]["warning"]
        assert "LLTH/memory/index.md" in first[0]["warning"]


def test_a_project_is_created_after_approval_and_listed(client):
    body = {"name": "Rent dispute", "setting": "ask"}
    path = "user/projects/rent-dispute"
    answer = client.post("/api/project", json=body).json()
    assert answer == {"approve": {"path": path, "name": "Rent dispute"}}
    assert client.get("/api/projects").json() == []
    assert client.post("/api/project", json=body | {"approved": True}).json() == {
        "saved": f"{path}/PROJECT.md",
        "project": {"key": "rent-dispute", "name": "Rent dispute"},
    }
    listed = [{"key": "rent-dispute", "name": "Rent dispute"}]
    assert client.get("/api/projects").json() == listed
    assert client.post("/api/project", json=body).status_code == 409


def test_another_project_rebuilds_the_start_block(
    client, server_alive, replies, monkeypatch
):
    async def short(_settings, _text):
        return 5

    monkeypatch.setattr(app_module, "count_tokens", short)
    client.post("/api/project", json={"name": "flat", "setting": "auto"})
    about = app_module.DATA_ROOT / "user" / "projects" / "flat" / "PROJECT.md"
    about.write_text("About the flat.")
    one = {"role": "user", "content": "hello"}
    for project, messages in ((None, [one]), ("flat", [one, one]), (None, [one, one])):
        client.post("/api/chat", json={"messages": messages, "project": project})
    systems = [sent[0]["content"] for _, sent in replies]
    assert ["About the flat." in s for s in systems] == [False, True, False]
    gone = client.post("/api/chat", json={"messages": [one], "project": "gone"})
    assert gone.status_code == 404


def test_a_draft_uses_the_current_expert_at_low_effort(client, server_alive, replies):
    said = [{"role": "user", "content": "hello"}]
    body = {"kind": "note", "messages": said}
    assert client.post("/api/draft", json=body).status_code == 200
    expert, messages = replies[0]
    assert (expert.name, expert.effort) == ("Writing", "low")
    assert [m["role"] for m in messages] == ["system", "user", "user"]
    assert messages[-1]["content"].startswith("Write a session note")
    empty = client.post("/api/draft", json={"kind": "note", "messages": []})
    assert empty.status_code == 422


def test_a_new_handoff_is_saved_in_auto_but_a_replacement_asks(client):
    body = {"kind": "handoff", "text": "# One\n\nText", "setting": "auto"}
    path = "LLTH/handoffs/HANDOFF.md"
    assert client.post("/api/note", json=body).json() == {"saved": path}
    second = body | {"text": "# Two\n\nOther"}
    answer = client.post("/api/note", json=second).json()
    assert answer == {"approve": {"path": path, "replaces": True}}
    assert "Text" in (app_module.DATA_ROOT / path).read_text(encoding="utf-8")
    client.post("/api/note", json=second | {"approved": True})
    assert "Other" in (app_module.DATA_ROOT / path).read_text(encoding="utf-8")
    assert list(app_module.DATA_ROOT.glob("LLTH/trash/*/LLTH/handoffs/HANDOFF.md"))


def test_a_note_for_a_project_that_is_gone_is_refused(client):
    body = {"kind": "note", "text": "x", "setting": "auto", "project": "gone"}
    assert client.post("/api/note", json=body).status_code == 409


def test_a_delete_asks_even_in_auto_and_a_memory_move_too(client):
    remember(client, setting="auto")
    path = "LLTH/memory/rent-is-due-on-the.md"
    body = {"path": path, "setting": "auto"}
    shown = {"path": path, "destination": None, "replaces": False}
    assert client.post("/api/file", json=body).json() == {"approve": shown}
    assert (app_module.DATA_ROOT / path).exists()
    move = body | {"folder": "LLTH/memory"}
    assert client.post("/api/file", json=move).status_code == 409
    assert client.post("/api/file", json=body | {"approved": True}).json() == {
        "saved": path
    }
    assert not (app_module.DATA_ROOT / path).exists()
    listed = client.get("/api/files?folder=LLTH/memory").json()
    assert listed == {"folders": [], "files": ["index.md"]}
    assert client.get("/api/files?folder=LLTH/settings").status_code == 404


def test_each_block_gets_a_syntax_line(client):
    answer = client.post("/api/syntax", json={"blocks": ["x = 1", "x ="]})
    ok, error = answer.json()
    assert ok == "Syntax: OK"
    assert error.startswith("Syntax: line 1: ")


@pytest.mark.skipif(not sandbox.available(), reason="the sandbox cannot start here")
def test_approved_code_is_run(client):
    answer = client.post("/api/run", json={"code": "print(6 * 7)"})
    assert answer.json() == {"ended": "finished", "output": "42\n", "cut": False}


def test_without_a_sandbox_nothing_is_run(client, monkeypatch):
    monkeypatch.setattr(sandbox, "available", lambda: False)
    assert client.get("/api/state").json()["sandbox"] is False
    assert client.post("/api/run", json={"code": "print(1)"}).status_code == 409


def test_another_website_cannot_run_code(client, monkeypatch):
    monkeypatch.setattr(sandbox, "run", lambda code: pytest.fail("the code ran"))
    for headers in ({"Content-Type": "text/plain"}, {}):
        answer = client.post("/api/run", content='{"code": "1"}', headers=headers)
        assert answer.status_code == 422


@pytest.mark.parametrize("host", ["127.0.0.1:8765", "localhost:8765"])
def test_the_app_answers_to_its_own_address(client, host):
    assert client.get("/", headers={"host": host}).status_code == 200


def test_another_host_name_is_refused(client):
    headers = {"host": "attacker.example:8765"}
    assert client.get("/", headers=headers).status_code == 400
    body = {"fact": "planted", "setting": "auto"}
    answer = client.post("/api/remember", json=body, headers=headers)
    assert answer.status_code == 400
    assert memories() == []


def test_the_browser_must_ask_again_for_the_page(client):
    assert client.get("/").headers["cache-control"] == "no-cache"


def test_the_expert_is_asked_for_tests(client, server_alive, monkeypatch):
    sent = []

    async def reply(_settings, _expert, messages):
        sent.extend(messages)
        yield {"text": "tests"}

    monkeypatch.setattr(app_module, "stream_reply", reply)
    messages = [{"role": "user", "content": "add two numbers"}]
    body = {"messages": messages, "code": "def add(a, b): ..."}
    assert client.post("/api/test", json=body).json() == {"text": "tests"}
    assert [m["role"] for m in sent] == ["system", "user", "user"]
    assert "def add(a, b): ..." in sent[-1]["content"]
