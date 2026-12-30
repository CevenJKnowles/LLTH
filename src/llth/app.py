"""The LLTH web app: serves the page and the API behind it."""

import asyncio
import json
import subprocess
import threading
import time
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager, suppress
from dataclasses import asdict, dataclass, field, replace
from datetime import date, datetime
from functools import cache
from typing import Annotated, Literal

from fastapi import Body, FastAPI, HTTPException, Request
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel

from llth import files, memory, notes, projects, sandbox
from llth.chat import count_tokens, stream_reply
from llth.experts import Expert, load_experts, load_identity, system_message
from llth.memory import TOKEN_LIMIT, Refused, StartBlock, start_block
from llth.paths import DATA_ROOT, EXPERTS_DIR, STATIC_DIR
from llth.servers import (
    ServerSettings,
    load_server_settings,
    read_context,
    start_server,
    stop_server,
    wait_until_ready,
)
from llth.settings import (
    AppState,
    ConfirmReach,
    SettingsError,
    load_app_settings,
    load_state,
    save_state,
)
from llth.storage import Storage, StorageError, needs_approval


@dataclass
class State:
    settings: ServerSettings
    experts: dict[str, Expert]
    current: str
    process: subprocess.Popen | None = None
    running_key: str | None = None
    loading_since: float | None = None
    load_error: str | None = None
    context: int | None = None
    saved: AppState = field(default_factory=AppState)
    identity: str = ""
    spelling: str = "british"
    reach: ConfirmReach = field(default_factory=lambda: ConfirmReach("new", "new"))
    start_block: StartBlock | None = None  # of the conversation in progress
    warned: bool = False  # that the start block is long, in this conversation


@cache
def current_state() -> State:
    """The app's state, built on first use so that importing reads no files.

    It starts with the last-used expert, or the first one if that expert is gone.
    Raises SettingsError when a file is wrong or an expert names an unknown server.
    """
    settings = load_server_settings()
    experts = load_experts()
    if not experts:
        raise SettingsError(f"no expert files in {EXPERTS_DIR}")
    for key, expert in experts.items():
        if expert.server not in settings.servers:
            raise SettingsError(
                f"{key}.json: server: no server {expert.server!r} in servers.json"
            )
    saved = load_state()
    app_settings = load_app_settings()
    current = saved.last_expert if saved.last_expert in experts else next(iter(experts))
    return State(
        settings,
        experts,
        current,
        saved=saved,
        identity=load_identity(),
        spelling=app_settings.spelling,
        reach=app_settings.confirm_reach,
    )


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Start the current expert's server at launch; stop the server at exit."""
    state = current_state()
    begin_switch(state.experts[state.current].server)
    yield
    if process := running_process():
        stop_server(process)


app = FastAPI(lifespan=lifespan)
# a website whose name is made to point here still sends its own name (ADR-002 §2)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])


@app.get("/")
def index() -> FileResponse:
    """Serve the interface page; the browser asks again, so an update shows."""
    headers = {"Cache-Control": "no-cache"}
    return FileResponse(STATIC_DIR / "index.html", headers=headers)


@app.get("/api/state")
def get_state() -> dict:
    """What the page needs to draw itself: experts, current mode, server status."""
    state = current_state()
    servers = state.settings.servers
    server = servers[state.experts[state.current].server]
    loading = None
    if state.loading_since is not None:
        elapsed = time.monotonic() - state.loading_since
        loading = {"elapsed": round(elapsed, 1), "total": server.load_seconds}
    running = server_running() and state.loading_since is None
    return {
        "current": state.current,
        "experts": [
            {
                "key": key,
                "name": expert.name,
                "description": expert.description,
                "server": servers[expert.server].short,
                "load_seconds": servers[expert.server].load_seconds,
            }
            for key, expert in state.experts.items()
        ],
        "server": server.short,
        "running": running,
        "loading": loading,
        "context": state.context if running else None,
        "error": state.load_error,
        "sandbox": sandbox.available(),
        "accessibility": asdict(state.saved.accessibility),
    }


def save_choices(state: State) -> dict:
    """Write state.json; a failure comes back as a warning for the page."""
    try:
        save_state(state.saved)
    except OSError as error:
        return {"warning": f"The choice could not be saved: {error.strerror or error}"}
    return {}


def running_process() -> subprocess.Popen | None:
    """The model server process if it is alive, else None."""
    state = current_state()
    process = state.process
    return process if process and process.poll() is None else None


def server_running() -> bool:
    """True when a model server process is alive."""
    return running_process() is not None


def ensure_server(server_key: str) -> None:
    """Run the server for server_key; stop a different one first."""
    state = current_state()
    if process := running_process():
        if state.running_key == server_key:
            return
        stop_server(process)
    state.context = None
    state.process = start_server(state.settings, server_key)
    state.running_key = server_key
    try:
        wait_until_ready(state.settings, state.process)
        state.context = read_context(state.settings)
    except (RuntimeError, TimeoutError):
        stop_server(state.process)
        state.process = state.running_key = state.context = None
        raise


def begin_switch(server_key: str) -> None:
    """Mark the state as loading and run ensure_server in a background thread."""
    state = current_state()
    state.loading_since = time.monotonic()
    state.load_error = None
    threading.Thread(target=run_switch, args=(server_key,), daemon=True).start()


def run_switch(server_key: str) -> None:
    """Run ensure_server; keep a failure in the state; always end the loading."""
    state = current_state()
    try:
        ensure_server(server_key)
    except (RuntimeError, TimeoutError) as error:
        state.load_error = str(error)
    finally:
        state.loading_since = None


async def to_lines(events: AsyncIterator[dict]) -> AsyncIterator[str]:
    """Turn events into one JSON object per line."""
    async for event in events:
        yield json.dumps(event) + "\n"


@app.post("/api/mode")
def set_mode(key: str) -> dict:
    """Switch the expert; swap the server in the background if it needs one."""
    state = current_state()
    if key not in state.experts:
        raise HTTPException(status_code=404, detail=f"Unknown expert: {key}")
    if state.loading_since is not None:
        raise HTTPException(status_code=409, detail="A server swap is already running.")
    state.current = key
    state.saved = replace(state.saved, last_expert=key)
    warning = save_choices(state)
    server_key = state.experts[key].server
    if not server_running() or state.running_key != server_key:
        begin_switch(server_key)
    return get_state() | warning


@app.post("/api/accessibility")
def set_accessibility(
    key: Literal["always_highlight", "high_contrast"], on: bool
) -> dict:
    """Turn one accessibility choice on or off and save it."""
    state = current_state()
    choices = replace(state.saved.accessibility, **{key: on})
    state.saved = replace(state.saved, accessibility=choices)
    warning = save_choices(state)
    return get_state() | warning


def make_change(
    request: "Approval", reach: str, draft: Callable, save: Callable
) -> dict:
    """Save what draft describes, or first show it and wait for approval."""
    try:
        item = draft()
        ask = needs_approval(request.setting, reach, item.kind)
        if ask and not request.approved:
            return {"approve": item.shown}
        save(item)
    except Refused as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    except (StorageError, OSError) as error:
        raise HTTPException(status_code=500, detail=f"Not done: {error}") from error
    return {"saved": item.saved}


class Approval(BaseModel):
    setting: Literal["ask", "auto"]
    approved: bool = False


class Remember(Approval):
    fact: str


class NewProject(Approval):
    name: str


class ChangeFile(Approval):
    path: str
    folder: str | None = None  # where to move it; without one it is deleted


class SaveNote(Approval):
    kind: Literal["note", "handoff"]
    text: str
    project: str | None = None


@app.post("/api/remember")
def remember(request: Remember) -> dict:
    """Save a memory, or first say what would be saved and wait for approval."""
    storage = Storage(DATA_ROOT)
    return make_change(
        request,
        current_state().reach.memory,
        lambda: memory.draft(storage, request.fact, date.today()),
        lambda item: memory.save(storage, item),
    )


@app.get("/api/projects")
def get_projects() -> list[dict]:
    return [asdict(p) for p in projects.list_projects(Storage(DATA_ROOT))]


@app.post("/api/project")
def new_project(request: NewProject) -> dict:
    """Create a project, or first say what would be created and wait for approval."""
    storage = Storage(DATA_ROOT)
    answer = make_change(
        request,
        current_state().reach.documents,
        lambda: projects.draft(storage, request.name),
        lambda item: projects.create(storage, item, date.today()),
    )
    if "saved" in answer:
        key = answer["saved"].split("/")[-2]
        answer["project"] = {"key": key, "name": " ".join(request.name.split())}
    return answer


@app.post("/api/note")
def save_note(request: SaveNote) -> dict:
    """Save a drafted note or handoff, or first wait for approval."""
    state = current_state()
    storage = Storage(DATA_ROOT)

    def build() -> notes.Note:
        if request.project:
            projects.check_project(storage, request.project)
        expert = state.experts[state.current].name
        now = datetime.now()
        return notes.draft(
            storage, request.kind, request.text, expert, request.project, now
        )

    return make_change(
        request, state.reach.memory, build, lambda item: notes.save(storage, item)
    )


@app.get("/api/files")
def get_files(folder: str = "") -> dict:
    try:
        return files.listing(Storage(DATA_ROOT), folder)
    except Refused as error:
        raise HTTPException(status_code=404, detail=str(error)) from error


@app.post("/api/file")
def change_file(request: ChangeFile) -> dict:
    """Delete or move a file, or first wait for approval."""
    storage = Storage(DATA_ROOT)
    try:
        change = files.draft(storage, request.path, request.folder)
    except Refused as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    return make_change(
        request,
        getattr(current_state().reach, change.domain),
        lambda: change,
        lambda item: files.carry_out(storage, item),
    )


def ready_expert(state: State) -> Expert:
    """The current expert, if its model can answer now."""
    if state.loading_since is not None:
        raise HTTPException(status_code=503, detail="The model is loading.")
    if not server_running():
        raise HTTPException(status_code=503, detail="No model server is running.")
    return state.experts[state.current]


def with_system(state: State, expert: Expert, messages: list[dict]) -> list[dict]:
    """The conversation behind the expert's system message."""
    block = state.start_block.text if state.start_block else ""
    system = system_message(state.identity, state.spelling, expert.instructions, block)
    return [{"role": "system", "content": system}, *messages]


@app.post("/api/draft")
def draft_note(
    kind: Annotated[Literal["note", "handoff"], Body()],
    messages: Annotated[list[dict], Body(min_length=1)],
    project: Annotated[str | None, Body()] = None,
) -> StreamingResponse:
    """Stream the current expert's draft of a note or handoff, at low effort."""
    state = current_state()
    expert = replace(ready_expert(state), effort="low")
    storage = Storage(DATA_ROOT)
    try:
        if project:
            projects.check_project(storage, project)
        request = notes.instruction(storage, kind, project)
    except Refused as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except (StorageError, OSError) as error:
        detail = f"The saved files could not be read: {error}"
        raise HTTPException(status_code=500, detail=detail) from error
    messages = [*messages, {"role": "user", "content": request}]
    events = stream_reply(state.settings, expert, with_system(state, expert, messages))
    return StreamingResponse(to_lines(events), media_type="application/x-ndjson")


async def warn_if_long(
    state: State, block: StartBlock, events: AsyncIterator[dict]
) -> AsyncIterator[dict]:
    """The reply's events, after a warning if the start block is over its limit."""
    size = await count_tokens(state.settings, block.text)
    if size and size > TOKEN_LIMIT:
        state.warned = True
        yield {
            "warning": f"What LLTH reads at the start is {size} tokens, over the "
            f"limit of {TOKEN_LIMIT}. The longest part is {block.largest}."
        }
    async for event in events:
        yield event


@app.post("/api/test")
def write_tests(
    messages: Annotated[list[dict], Body(min_length=1)],
    code: Annotated[str, Body()],
) -> StreamingResponse:
    """Stream tests for a block, written by the current expert."""
    state = current_state()
    expert = ready_expert(state)
    messages = [*messages, {"role": "user", "content": sandbox.test_request(code)}]
    events = stream_reply(state.settings, expert, with_system(state, expert, messages))
    return StreamingResponse(to_lines(events), media_type="application/x-ndjson")


@app.post("/api/syntax")
def syntax(blocks: Annotated[list[str], Body(embed=True)]) -> list[str]:
    """A line on each Python block of a reply: whether it parses."""
    return [sandbox.check_syntax(block) for block in blocks]


@app.post("/api/run")
async def run_code(
    request: Request,
    code: Annotated[str, Body(embed=True)],
    tests: Annotated[str | None, Body()] = None,
) -> dict:
    """Run approved code in the sandbox; a page that stops waiting stops the run."""
    if tests is not None:
        code = sandbox.test_program(code, tests)
    if not sandbox.available():
        raise HTTPException(status_code=409, detail="The sandbox is not available.")
    task = asyncio.create_task(sandbox.run(code))
    try:
        while not task.done():
            if await request.is_disconnected():
                return {}
            await asyncio.wait({task}, timeout=0.1)
        return task.result()
    except OSError as error:
        detail = f"The code could not be run: {error.strerror or error}"
        raise HTTPException(status_code=500, detail=detail) from error
    finally:
        task.cancel()  # does nothing to a finished run
        with suppress(asyncio.CancelledError, OSError):
            await task


@app.post("/api/chat")
def chat(
    messages: Annotated[list[dict], Body(embed=True)],
    project: Annotated[str | None, Body()] = None,
) -> StreamingResponse:
    """Stream the reply to the conversation, one JSON object per line."""
    state = current_state()
    if not messages:
        raise HTTPException(status_code=422, detail="There is no message to answer.")
    expert = ready_expert(state)
    # built for the first message of a conversation, and again for another project
    new = len(messages) == 1
    block = state.start_block
    build = new or block is None or block.project != project
    if build:
        try:
            storage = Storage(DATA_ROOT)
            if project:
                projects.check_project(storage, project)
            block = state.start_block = start_block(storage, project)
        except Refused as error:
            raise HTTPException(status_code=404, detail=str(error)) from error
        except (StorageError, OSError) as error:
            detail = f"The saved files could not be read: {error}"
            raise HTTPException(status_code=500, detail=detail) from error
    if new:
        state.warned = False
    events = stream_reply(state.settings, expert, with_system(state, expert, messages))
    if build and block.text and not state.warned:
        events = warn_if_long(state, block, events)
    return StreamingResponse(to_lines(events), media_type="application/x-ndjson")
