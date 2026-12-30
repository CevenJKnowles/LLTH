# Changelog

All notable changes to LLTH are recorded in this file. The format follows [Keep a Changelog](https://keepachangelog.com/), and the version numbers follow [Semantic Versioning](https://semver.org/) (ADR-014).

## [Unreleased]

### Added

- **`/test`** (ADR-015 §3): the current expert writes tests for a Python block of the last reply; they are shown, and after your approval run with it in the sandbox. Every test is run and reported, and finding none counts as a failure.
- **`/run`** (ADR-015): runs a Python block of the last reply in a `bwrap` sandbox after your approval, with no network or access to your files, and within limits of time, memory and output. The result joins the conversation.
- **A syntax line under each Python block** of a reply (ADR-015 §2): `Syntax: OK`, or the line and the error. Nothing is run.
- **`/remember` and `/confirm`** (ADR-007 §3 and §6): `/remember <fact>` saves a memory and its index line without calling a model, after your approval in `ask`, the setting of every new session. `/confirm` switches to `auto`.
- **`/project`** (ADR-007 §3): choose a project, or start one by typing `/project <name>`, after your approval in `ask`. With a project chosen, the experts read its `PROJECT.md` and handoff, and the bottom line names it.
- **`/note` and `/handoff`** (ADR-007 §3): the current expert drafts a session note or handoff at low effort; it is shown, then saved after your approval or, in `auto`, within your limits. `/clear` offers a note first.
- **`/delete` and `/move`** (ADR-007 §3): a keyboard menu browses the data folder. A deleted or replaced file goes to the trash, and a memory that is deleted or moved away leaves the index. Settings, experts, trash and logs are not listed.
- **The experts read what is saved** (ADR-007 §3): at the start of a conversation they get the preference files, the memory index and the handoff, when these have content. Over 1,000 tokens LLTH warns, names the longest file and still sends everything.
- **`/accessibility`** (ADR-006 §7): always show the box round the prompt, and high-contrast colours from the same palette, which also apply when the system asks for more contrast. Both are kept in `state.json`. No accessibility conformance is claimed.
- **Replies are shown formatted** (ADR-006 §2a): headings, lists, emphasis, inline code, code blocks and tables, also while a reply streams. Other syntax and the user's own messages are shown as written.
- **`llth` creates what is missing in the data folder** when it starts and names each file it creates: the folders, three empty preference files, `app.json` and `servers.json` (`src/llth/data_root.py`, ADR-007 §2). Existing files stay unchanged.
- **A system message for every expert** (ADR-005 §3): the identity text, the spelling line and the expert's instructions. In a first test, Writing and Think brought up the identity text in some ordinary replies, and Writing, then at low effort, refused some tasks.
- **The `spelling` setting in `app.json`** (`british`, `american` or `both`, ADR-007 §5). The key is required: an `app.json` without it stops LLTH with a message naming the key.
- **The Default expert,** first in the menu and used on first run.
- **The user's own experts** (ADR-005 §3): a file in `LLTH/experts/` under the data folder adds an expert, or replaces the one of LLTH's with the same name.
- **A first probe of tool calling** on the four experts (`DOC-IMPL-022`), with its script and raw data. No expert met the bar; the record states why the scores do not measure performance in LLTH and sets criteria for later model tests.

### Changed

- **Writing runs at medium effort** instead of low (ADR-005 §3).
- **LLTH's experts are part of the program** (`src/llth/experts/`, ADR-005 §3), so a clone of the repository has them and an update can change them. The data folder holds only the user's own experts.
- **The decisions behind these changes** are ADR-005 v1.10, ADR-007 v1.21 and ADR-011 v1.6, which also set out the Job Search expert. It is not built yet.

### Fixed

- **LLTH answered requests under any host name,** so a website could have reached it by pointing its own name at this computer; it now answers only to `127.0.0.1` and `localhost` (ADR-002 §2).
- **A drafted note or handoff could record details from an example or template as facts;** the request now tells the expert to take facts from your messages. This happens less often, not never.
- **The instruction to approve a change was hard to read;** it is now in the lighter Labradorite (ADR-006 §6).
- **Enter and Esc did nothing after a click in the conversation** while a change waited for approval or a reply was coming.
- **The browser could show an old copy of the page** after an update; it now asks for the page again each time.

## [0.0.4] - 2026-12-24

Fourth tagged version. LLTH has its interface page: chat with the experts in the browser. The backend gains the settings and storage modules, and the test suite has 171 tests.

### Added

- **A settings module with strict reading** (`src/llth/settings.py`, ADR-007): every settings and expert file must carry `"version": 1`, and a missing file, broken JSON, an unknown or missing key, or a value of the wrong type or outside its choices stops LLTH with a message that names the file and the key.
- **`state.json`,** written by LLTH while it runs, holds the last-used expert and the accessibility choices. A missing file means the defaults.
- **A storage layer** (`src/llth/storage.py`, ADR-007 §6) that carries out every change of the user's files under the root: write, append, move and delete. A path may not leave the root, and the folders `LLTH/settings/`, `LLTH/experts/`, `LLTH/run/`, `LLTH/trash/` and `LLTH/logs/` are refused. It is not yet connected to a command.
- **A trash and a log for every change.** A file that is overwritten, replaced by a move or deleted is moved or copied to `LLTH/trash/<date and time>/<its path>`, and each change adds one line to `LLTH/logs/changes-<year-month>.log`, in every confirmation setting.
- **The approval rule of `Confirm`:** `ask` always asks before a change, and `auto` asks only for the kinds of change beyond the reach set for that domain in `app.json` (`new`, `change` or `all`).
- **The context size of the running model server** is read from its `/props` answer once the server is ready and reported by `GET /api/state` as `context` (`null` while a server loads), for the overview line of the page (ADR-006 §5).
- **The interface page** (`src/llth/static/index.html`, ADR-006): the window with the title bar, the chat, the command prompt and the overview line. The overview line shows the context size, `Confirm: ask` and the current expert from `GET /api/state`, which the page asks again every second while a model loads. Problems appear in the chat as a labelled warning.
- **Commands on the page:** typing `/` opens a menu of the commands that narrows as more is typed (arrow keys, Enter, Esc). `/clear` starts a new conversation, `/help` lists the commands, and an unknown command shows a warning.
- **Chat on the page:** a message is sent with Enter and the reply appears as it arrives. While the model works, a waiting line counts the seconds (`Thinking… 42 s (Esc to stop)`) and the prompt is read-only. Esc stops a reply, which stays in the chat with `! Stopped`; a reply that reaches its limit shows `! Stopped at the length limit`. The overview line shows the context used and the tokens per second of the last reply. A reply is shown once complete when the system asks for reduced motion.
- **`/mode` and the expert menu:** the menu lists the experts with their descriptions and says `(current)` or, for an expert on the other model server, `(loads <model>, about N s)`. A switch within the same server is instant. A switch that needs the other server shows a load line in the chat (`Loading Coding [bar] 9 s of about 14 s`, held at 95% until the server is ready) while the prompt is read-only. The same line appears when the page is opened while the first model is still loading. A warning from the server, such as a choice that could not be saved, appears in the chat.

### Changed

- **`GET /api/state` lists for each expert its server and the load time of that server** (`server`, `load_seconds`), which the expert menu uses.
- **`GET /api/state` reports `context` as `null` while no model server is running,** where it used to keep the size of the last server.
- **The `usage` event of the reply stream carries `tokens_per_second`,** taken from the model server's timings (`null` when the server gives none).
- **LLTH checks all its settings before it starts** (`app.json`, `servers.json`, the expert files, and that every expert names an existing server) and ends with one line, `LLTH cannot start: <file>: <key>: <problem>`, where it used to show a traceback.
- **LLTH starts with the last-used expert** and remembers the choice made with `/mode`. If that expert no longer exists, it starts with the first.
- **Existing settings files need two additions:** `"version": 1` in `servers.json`, `app.json` and every expert file, and the keys `ocr_model` and `confirm_reach` in `app.json` (ADR-007 §5).

### Fixed

- **A failure of the model server during a reply is reported** as a warning in the chat (`The model server answered 500.` or `The model server stopped answering.`). The text that had arrived stays. Before, the page received a broken stream and no message. If LLTH itself has stopped, the page says `The connection to LLTH was lost.`
- **After the model server has stopped, the page asks LLTH again** (after a failed reply or a refused message), so the overview no longer shows the old context size, and choosing the current expert in `/mode` starts the server again. The menu says `(current, not running)` meanwhile. Before, the only way back was to choose another expert.
- **A failed write of `state.json` no longer fails the switch of the expert.** The expert still changes, and the answer of `POST /api/mode` carries a `warning` that the choice could not be saved.

## [0.0.3] - 2026-12-19

Third tagged version. The reply stream of the backend is complete, the code has a test suite, and a code check runs on every push to `main` and every pull request.

### Added

- **The reply stream reports the model's reasoning, the finish reason and the token usage** as separate events, so that the interface can show the waiting time and the message at the length limit (`src/llth/chat.py`).
- **A test suite of 56 tests** for the reply stream, the expert and server settings, process start and readiness, and the routes of the app. The stream tests replay chunks recorded from the real server; the others use stand-in processes and servers.
- **A code check in continuous integration** (lint, format check and tests) on Python 3.12 to 3.15 (ADR-012), with a badge in the README.

### Changed

- **Every request carries the expert's reasoning effort and reply limit** (`max_tokens`); the expert files take a required `max_tokens` key (ADR-005).
- **The application builds its state on first use,** so that importing the module reads no files.

### Fixed

- **An answer left in the reasoning field after the end-of-thinking marker** is recovered as the reply instead of being lost (KI-028). An answer written before the marker in the answer field is not handled.
- **An empty conversation is refused** with status 422 instead of reaching the model server.

## [0.0.2] - 2026-12-18

Second tagged version. The backend has run against real model servers for the first time, and the design was amended after the measurements.

### Added

- **Records of the first measurements on the backend:** a probe of way B (a model proposing a file change in a fixed block) on the K2 3.7B experts, which did not meet its pass bar (`DOC-IMPL-018`); a speed check of the llama.cpp release build b13435 against the source build on the two fleet models (`DOC-IMPL-019`); the first run of the backend against real servers, in which all eight checks passed (`DOC-IMPL-020`); and the reply lengths of the recorded runs with rough per-expert limits (`DOC-IMPL-021`). Raw data, scripts and checksums are in `benchmarks/`.
- **Known issues** KI-027 to KI-029: way B, the answer left in the reasoning field, and the rough reply limits.

### Changed

- **Planning (`Confirm: plan`) moves to a future version,** because way B did not pass its probe. The first version has the confirmation settings `ask` and `auto` (ADR-006, ADR-007).
- **The installer's llama.cpp is pinned to the release build b13435** (Linux, CUDA 12.8). Building from source is the developer path (ADR-013, ADR-002, ADR-003).
- **Each expert has a limit on the length of one reply** (Writing 4,000, Administration 6,000, Coding 8,000, Think 16,000 tokens). The values are rough and are to be replaced after a test (ADR-005, ADR-006, ADR-007).

### Fixed

- The older benchmark scripts under `benchmarks/scripts/models/` and `benchmarks/scripts/speed/` found the project folder one level too high.

## [0.0.1] - 2026-12-18

First tagged version. The repository holds the architecture decisions, the benchmark evidence and the first part of the backend.

### Added

- **Architecture decision records** ADR-001 to ADR-014, with an index (ADR-000): the inference engine and its build, the model selection and benchmark protocol, the fleet and its experts, the interface, storage and memory, document intake, export, the documentation and code checks, the Python project layout, the installer and release versioning.
- **Benchmarks:** speed measurements of six open-weight models with llama.cpp, a blind quality test of 20 prompts, reasoning-effort probes and model swap times, with raw logs and a checksum manifest.
- **Backend of the first interface slice** (Python, FastAPI): settings and expert loaders, start and stop of `llama-server`, streamed chat, a local web application with routes for state, mode switching and chat, and the `llth` command. It has run against stand-in servers only; no model has run through it.
- **Documentation standard, ADR policy and developer guide,** and a documentation check that runs on every push and pull request.
- **Licences:** Apache-2.0 for code, CC BY-NC 4.0 for documentation and CC BY 4.0 for benchmark data.

[Unreleased]: https://github.com/CevenJKnowles/LLTH/compare/v0.0.3...HEAD
[0.0.3]: https://github.com/CevenJKnowles/LLTH/compare/v0.0.2...v0.0.3
[0.0.2]: https://github.com/CevenJKnowles/LLTH/compare/v0.0.1...v0.0.2
[0.0.1]: https://github.com/CevenJKnowles/LLTH/releases/tag/v0.0.1
