---
id: ADR-007
title: Storage and Memory, Directory Tree, Locations and Confirmation
type: adr
status: amended
version: v1.24
canonical: true
scope: llth
audience:
  - developer
  - maintainer
  - operator
created: "2026-11-07"
updated: "2026-12-30"
tags:
  - llth
  - adr
  - storage
  - memory
  - architecture
relationships:
  related:
    - ADR-002
    - ADR-005
    - ADR-006
    - DOC-OVW-019
    - DOC-OVW-020
    - ADR-013
provenance:
  - human
  - Claude Opus 5.5 (assist)
  - Claude Sonnet 5.5 (assist)
  - Claude Sonnet 5.6 (assist)
---

# ADR-007 — Storage and Memory, Directory Tree, Locations and Confirmation

## Status

Amended (v1.24)

---

## 1. Context

ADR-006 (accepted) builds the interface and says that its saved settings (the last-used expert and the accessibility setting) depend on a storage decision. The designer also wants a memory setup in which projects and session notes are saved, and in which every expert works in the same place. This ADR decides where LLTH's files live, how they are arranged, who may change them and how, and how the user stays in control. The designer's requirements, in the designer's words, are in `DOC-OVW-020`; it is the brief for this ADR.

### Decision drivers

- **The user chooses where the files live** and how memory and documents are handled.
- **Independence and openness** (ADR-004): plain readable files in folders, not a hidden store, so that the user can see, open, edit, copy and delete what LLTH keeps.
- **One place for every expert:** all experts have the same access to one directory.
- **Control:** a model never changes a file on its own. The user decides, during a session, how much LLTH may do without asking.
- **ADR-002:** everything for the project lives in one folder, and removal is deleting that folder. A root the user has moved elsewhere has to fit that idea.
- **What the machine does for backups** (checked read-only on 2026-11-07): `/` and `/home` are separate btrfs subvolumes (`@` and `@home`) on one partition; the project is in `@home`. Timeshift is installed, but its configuration shows btrfs mode off, no backup device and every schedule off. Whether any snapshot exists is **unverified**, because listing needs root.

### Rationale

Plain folders and files fit the project's openness and the designer's wish to see and handle everything by hand. Putting the model's work behind LLTH's own code, with the user in charge of how much runs unasked, makes it possible to give every expert write and delete access without letting a model, or a document it reads, change a file silently. Because the user's files sit where the machine takes no snapshots, the design carries its own undo: a trash folder and a log.

---

## 2. Decision

### §1 The root, and where it lives

- LLTH's memory and storage files live under **one root folder**.
- **The root has a default location inside `$LLTH_HOME`, the folder `data/`, and the user may choose to move it** at installation (ADR-013 §7).
- **A tiny pointer file kept beside the code holds the root's location and nothing else.** It is how the code finds the root when it has been moved. Everything else is read from `LLTH/settings/`.
- The root has exactly two parts, `LLTH/` and `user/`.

### §2 The directory tree

The two parts and the four user folders are the designer's; the folders below them are confirmed by the designer.

```
<root>/
├── LLTH/
│   ├── experts/         the user's added or replacement experts; empty on installation
│   ├── memory/
│   │   ├── index.md     one line per memory, like a table of contents
│   │   └── ...          one file per memory, each with frontmatter
│   ├── sessions/        one note per session that belongs to no project, dated
│   ├── handoffs/        the note a new session reads first, for work outside any project
│   ├── settings/        saved settings, as readable JSON
│   ├── run/             the record of the llama-server that LLTH started (server.json)
│   ├── trash/           what LLTH replaced or deleted, so that it can be put back
│   └── logs/            what LLTH wrote or deleted, and when
└── user/
    ├── preferences/     about-me.md, style.md, defaults.md, templates/
    ├── projects/
    │   └── <project>/   PROJECT.md, HANDOFF.md, notes/, documents/, code/, outputs/
    ├── documents/       originals/, converted/, outputs/
    └── code/
        └── <name>/      README.md and the code
```

- **A project** is a folder that holds everything for one piece of work. Inside it, `documents/` has the same three parts as the root `user/documents/` (`originals/`, `converted/`, `outputs/`). Any expert can open any project.
- **The user may add their own folders** under `user/`, and LLTH can see them.
- **The root holds only the user's settings and content.** LLTH's own experts and what they are told are part of the program; the user may add or replace experts in `LLTH/experts/` (ADR-005 §3).
- **LLTH's code creates the root:** the folders of this tree, `app.json` and `servers.json`. The installer calls it. Run again, it adds what is missing and leaves existing files unchanged. Nothing that LLTH needs in order to start is made by hand.
- **The preference files.** The same code creates `about-me.md`, `style.md` and `defaults.md` empty, so that the user finds them; an empty file adds nothing to the start block.
- **`LLTH/run/server.json`** holds the process id and the exact command of the server that LLTH started (ADR-006 §6). LLTH writes it when it starts the server and removes it when it stops the server, in every Confirm setting; it is operational and not a change in the sense of §6. It carries `"version": 1` and is read strictly (§5).
- **Where replaced or deleted files go:** `LLTH/trash/`, so that a replacement or a delete can be undone. The user can open and empty it like any folder.

### §3 Memory, session notes and handoffs

- A **session note** records what happened in one session. A **memory** is a lasting fact that LLTH keeps across sessions. A **handoff** is the note a new session reads first.
- `user/preferences/` is what the user wrote about themselves (three plain files that every expert reads at the start of a session and the user can edit). `LLTH/memory/` is what LLTH noted on its own.
- Notes and handoffs exist at two levels: inside a project (`notes/` and `HANDOFF.md`) and, for work outside any project, in `LLTH/sessions/` and `LLTH/handoffs/`.

**Projects.** `/project` opens a menu of the projects under `user/projects/`, `No project` and `New project`. The choice holds for the session, and every session starts with no project. `New project` asks for a name and creates the project folder with its subfolders and a `PROJECT.md` (frontmatter `name` and `created`; the user writes the body); it is a change of kind 1 (§6). The name is typed after `/project`; the folder is named by a slug of it, `PROJECT.md` keeps the name as typed, and a name already taken is refused. With a project set, notes, filed documents and exports go to that project; with none, they go to `LLTH/sessions/`, `LLTH/handoffs/` and `user/documents/`.

**When they are written.** Only on the user's command, plus one offer at `/clear`:

| Command | Writes | Kind |
|---|---|---|
| `/remember <fact>` | a memory file and its line in `index.md`, both built by LLTH from the text, with no model call | 1 |
| `/note` | a session note, drafted by the current expert from the conversation and shown before it is saved | 1 |
| `/handoff` | the handoff, drafted by the current expert from the conversation and the current handoff and shown before it is saved; it replaces the old file, which goes to the trash | 2 |

- `/clear` on a conversation that has no session note offers one first; the prompt shows `(Enter to save a note first, Esc to skip)`. Nothing is written when LLTH quits or when the browser tab closes.
- The confirmation rules of §6 apply to each command. In `confirm_reach` (§5) the key `memory` covers memories, session notes and handoffs: with `new`, `/remember`, `/note` and the offer at `/clear` are written without asking and `/handoff` asks; with `change` or `all`, `/handoff` is written without asking as well.
- `/delete` and `/move` (§6, way A) open a keyboard menu that browses the root and picks the file; `/move` then asks for the destination folder. A memory is removed with `/delete` on its file, and its line in `index.md` is removed in the same action; the line is also removed when `/move` takes a memory out of `LLTH/memory/`. `/move` puts a file only into an existing folder and does not rename it.

**Drafts.** The current expert drafts a note or handoff at low reasoning effort. The draft cannot be edited before it is saved: Enter saves it and Esc discards it, and the file can be edited afterwards. Esc while the note of `/clear` is being drafted stops the draft and keeps the conversation. After a note is saved, `/clear` offers another only if the conversation has continued.

**Formats.** These are the user's files, not documents of the repository, so they do not follow the documentation standard.

- **A memory** is `LLTH/memory/<name>.md`, where `<name>` is a slug of the first five words of the text. A name already taken gets `-2`, `-3` and so on, so that no memory is overwritten; a fact already saved with the same text is refused with a note. Its frontmatter is `name`, `description` (the text as one line) and `created`, and its body is the fact. `index.md` has one line per memory: a list item with the `name` as a Markdown link to the file, then a colon and the `description`.
- **A session note** is `<YYYY-MM-DD>-<HHMM>-<slug>.md`, with the slug taken from a title that the model proposes. Its frontmatter is `title`, `date`, `expert` and `project` (empty with no project), and its body has the sections Asked, Done, Decided and Open.
- **A handoff** is `HANDOFF.md` with the same frontmatter and the sections State, Next and Open.

**What the model receives.** At the start of a conversation, and again when `/project` changes, LLTH builds the start block from the three preference files, the memory index, and the current project's `PROJECT.md` and `HANDOFF.md` (with no project, `LLTH/handoffs/HANDOFF.md`). Its size counts in the Context figure. The limit is 1,000 tokens (an estimate, about 3% of the 34,816-token window, to be confirmed by measurement). The limit is fixed in the code, not a setting, and `llama-server`'s tokenizer counts the block. Above it, LLTH warns once in the conversation, names the largest file and sends the whole block; it never cuts text. Each file in the block has a short heading over it and is sent without its frontmatter. Full memory files and notes join a conversation only when the user attaches them with `/open` (ADR-008 §6a). The start block is the last part of the system message of ADR-005 §3; when there is nothing to put in it, the message ends with the expert's instructions.

### §4 Documents

- Documents are stored as **originals, converted files and outputs**, in the three folders of §2, in the project or at the root of `user/documents/`.
- **Originals are not destroyed.** LLTH stores the originals and the outputs in the user's directory, so that the user may add or delete as they like. This replaces the destruction of the original in `DOC-OVW-019` DI-5.
- An original and its converted files **share one name stem** (for example `2026-11-07-tenancy-agreement.pdf`, `.md` and `.json`), so that they pair easily. The converted `.md` has frontmatter for the text details and the `.json` holds the formatting data (`DOC-OVW-019` DI-2 and DI-3). How documents are read and converted is the intake ADR's decision.

### §5 Settings

- Settings are **plain readable JSON files in `LLTH/settings/`**.
- The code reads each setting from there and from nowhere else, so that **a change to a setting file changes behaviour where it applies**.
- **At installation the user chooses** where the files live (§1) and how far "automatic" reaches (§6), for memory and for documents separately (ADR-013 §7).

**Three files, split by who writes them.** LLTH never rewrites a file that the installer or the user writes, so a hand edit is never overwritten.

| File | Written by | Keys |
|---|---|---|
| `servers.json` | the installer; the user may tune it | `port` of `llama-server`, `binary`, and the servers of ADR-005 §4 (`label`, `short`, `load_seconds`, `args`) |
| `app.json` | the installer, from the answers of ADR-013 §7; the user may edit it | `port` of the page, `ocr_model` (`best` or `fast`), `spelling` (`british`, `american` or `both`), `confirm_reach` with `memory` and `documents`, each `new`, `change` or `all` |
| `state.json` | LLTH, while it runs | `last_expert` (the file stem of an expert), `accessibility` (`always_highlight` and `high_contrast`, each `true` or `false`) |

- **`spelling`** sets the spelling line of the system message (ADR-005 §3). The default is `british`. With `both`, LLTH follows the spelling of the user's text. Code is written in American English in every case.
- **The file format version.** The key `spelling` is part of version 1: no installer has been released, so no older file exists to upgrade.
- **`confirm_reach`** names how far automatic reaches (§6): `new` is kind 1, `change` is kinds 1 and 2, `all` is kinds 1 to 3. The default is `new`.
- **A missing `state.json`** means the defaults: the first expert (Default), no permanent highlight and the default colours.
- **Every settings file and every expert file** (ADR-005 §3) **carries `"version": 1`** and is read strictly: broken JSON, an unknown key, a missing key or a wrong value stops LLTH with a message that names the file and the key. A later format gets a new version number, and the installer upgrades older files when it runs again (ADR-013 §11).
- The location of the root is not a setting: it is in the pointer file (§1).

### §6 Who changes what, and how

**All experts have the same access to one directory.** No expert has special rights. A model never touches the disk. LLTH's own code does all the writing, saving, moving and deleting. **LLTH's code never acts outside the root, with no exceptions**.

**Two ways, A and B**:
- **A. The user gives the commands** (for example `/save`, `/delete`, `/move`) and LLTH carries them out. It needs nothing special from a model and works with every expert.
- **B. The model proposes and the user approves.** The model writes a small, fixed-format block; LLTH reads it, shows exactly what would change, and acts after the user approves. It was probed on the K2 3.7B experts on 2026-12-18 and did not meet the pass bar (`DOC-IMPL-018`). **It is not part of the first version** and is planned for a future version (`DOC-IMPL-001` KI-027).
- **C. The model's built-in tool calling is left for a future version** (see Non-goals).

**Three kinds of change, and what "automatic" covers**:
- **Kind 1:** creating a new file or appending a note (memory and session notes, and filing a document, are of this kind).
- **Kind 2:** changing or overwriting an existing file. The old version goes to the trash first.
- **Kind 3:** deleting a file. It goes to the trash folder and leaves a line in the log.
- **Anything LLTH replaces or deletes goes to the trash first**, so that one undo covers both.
- **In manual,** LLTH asks before every change of every kind. **In automatic,** LLTH acts without asking for the kinds of change the user allowed; the other kinds still ask. **Planning is planned for a future version** (below).
- **The installation question sets how far "automatic" reaches.** The default is kind 1 only, so overwrites and deletes still ask. The user may widen it, up to all three kinds, at installation and later in `LLTH/settings/`, for memory and for documents separately.
- This also answers the risk of hidden instructions in documents: every session starts in manual, and automatic reaches only the kinds the user allowed (by default, new files and notes), so a document that tries to push an expert into overwriting or deleting a file meets a confirmation by default.

**How LLTH's code carries out a change.** One module (`storage.py`, ADR-011 §1) does all the writing, appending, moving and deleting, so that the rules below hold in every command.

- **The root guard.** Every path is given relative to the root. The module refuses an absolute path, a path that leaves the root (with `..` or through a link that points outside it), and the folders `LLTH/settings/`, `LLTH/experts/`, `LLTH/run/`, `LLTH/trash/` and `LLTH/logs/`: the settings files are written as §5 describes, the experts are the user's to write by hand, and LLTH manages the other three folders itself. The user can still edit all of them by hand.
- **Writing.** A write creates the file if it does not exist (kind 1) and overwrites it if it does (kind 2). An append is kind 1. Every write goes through a temporary file, so that a file is never half written.
- **Moving** is kind 2. If the destination exists, that file goes to the trash first.
- **The trash.** What LLTH replaces or deletes is moved to `LLTH/trash/<YYYY-MM-DD-HHMMSS>/<its original path under the root>`, so that no two items clash and a file is put back by moving it back. The first version has no undo command: the trash is the undo, and the user may empty it like any folder.
- **The log.** Every change adds one line to `LLTH/logs/changes-<YYYY-MM>.log`, in plain text: the date and time, the action (`create`, `append`, `overwrite`, `move` or `delete`), the path under the root and, for a replaced or deleted file, the path of its copy in the trash. The log is written in every Confirm setting.
- **Which reach applies.** The command that asks for a change says whether it concerns `memory` or `documents` (`/remember` says memory, `/save` says documents); the module does not infer it from the path. `/delete` and `/move` go by the location of the file: under `LLTH/` it is memory, under `user/` it is documents. `ask` always asks. `auto` asks when the kind of change is beyond the reach that `app.json` sets for that domain.

**The user decides, during a session, whether confirmations are manual or automatic.** The root rule, the log and the trash stay on in every setting: even when confirmations are automatic, a delete goes to the trash and leaves a line in the log. **The setting is shown clearly in the interface:** on the bottom line, with the label **"Confirm"** and the words `ask` and `auto`: `Confirm: ask`, `Confirm: auto`, beside `Mode:`. **A change of setting shows at once on the bottom line and adds a short line to the chat, `Confirm: auto`.** Screen readers are told the change in full words, "Confirmation: automatic", by that same chat line (a live region), so it is announced once and not twice. **While a change waits for approval, the prompt shows the instruction in Labradorite** (ADR-006 §6): `(Enter to approve, Esc to cancel)`.

**Planning (a future version).** Planning needs the model to propose changes (way B), which did not pass its probe on the K2 3.7B experts (`DOC-IMPL-018`; `DOC-IMPL-001` KI-027). It is not part of the first version, which has the settings `ask` and `auto`. The design is kept for the version that brings it. LLTH works out what it would do and shows a plan, listing the files it would create, change or delete. It changes nothing until the user approves. **The user chooses whether to carry out the whole plan or to go through it step by step.** If a step fails during a plan, LLTH stops at that step, leaves the rest undone and tells the user; anything already changed is in the trash and the log. After a plan has run, the setting stays "plan", ready for the next plan. In that version the bottom line gains `Confirm: plan`, screen readers hear "Confirmation: planning", and the prompt shows `(Enter to run all, S to go step by step, Esc to cancel)` for a plan and `(Enter to do this step, S to skip it, Esc to stop)` for each step.

**Every session starts in manual, whatever was chosen at installation.** The user switches to automatic, and back to manual, from the prompt during the session (for example with a `/confirm` command), and a switch lasts only for that session. A session is the open page: a reload returns to manual, and `/clear` keeps the setting. The installation choice does not set the starting setting; it sets how far automatic reaches.

### §7 Backups and snapshots

- This ADR does **not** rely on snapshots. The user's files sit in `@home`, which Timeshift is recorded as not covering, and its configuration shows nothing scheduled (see Context). The trash folder is the undo that LLTH provides, and the log is the record of what it did.
- A backup of the root is the user's responsibility, or something LLTH may offer in a later ADR. A root moved to another drive has different protection again.
- Whether any btrfs snapshot exists on the reference machine is unverified.

---

## 3. Consequences

### Positive

- The user sees, opens and edits everything LLTH keeps; nothing is hidden in a store.
- Every expert works on the same files, so the next mode finds the same notes and handoff.
- A model, or a document it reads, cannot change a file silently: LLTH's code does the work, the user sets how much runs unasked, and deletes are recoverable and logged.
- The user chooses where the files live, and moving them needs only the pointer file to change.
- The root is made by code, so a new installation has the same folders and settings as any other.
- The ADR-006 settings (last-used expert, accessibility) have a place, so that part of the interface can be built once this ADR is accepted.

### Negative

- **The user's files are not snapshotted** on the reference machine. LLTH therefore keeps the undo itself: anything it replaces or deletes goes to the trash first. The trash undoes only what LLTH itself changed; the log records changes but holds no copies.
- **Way B did not pass its probe on the K2 3.7B experts** (`DOC-IMPL-018`) and is not part of the first version, so planning is deferred with it (`DOC-IMPL-001` KI-027). Only way A (the user's commands) is relied on.
- **The pointer file is a single point of failure:** if it is lost or wrong, the code cannot find a moved root.
- **Asking first slows work.** Automatic mode removes the check.
- **The trash grows,** faster because replaced files go there too, until the user empties it; this ADR does not decide how or when.
- **Storing originals** keeps sensitive documents on disk for as long as the user keeps them. This is the user's choice, but it removes the privacy of destruction that `DOC-OVW-019` DI-5 had.

### Implementation notes

- Way B was probed on 2026-12-18 on the K2 3.7B experts, in the manner of the effort probes (`DOC-IMPL-015`); Coding and Think (K2 MoVA) were not probed. A further probe comes before any use of it.
- The place of the pointer file, the default folder name, and the file formats are chosen at build time.
- Each item in the trash keeps its original location, in its name or in the log, so that it can be put back.

### Related

- ADR-002 — Native User-Space Install, No Docker, Localhost Only (one folder; Timeshift note)
- ADR-005 — Fleet Selection, Roles and Category Profiles (the experts and the system message)
- ADR-006 — Interface, a Local Web Page with an Expert Menu (the saved settings; the bottom line)
- `DOC-OVW-019` — Interface and document handling requirements (document intake; DI-5 replaced by §4)
- `DOC-OVW-020` — Storage and memory requirements (the brief for this ADR)

---

## 4. Non-goals

- How documents are read, converted, filed and exported (the intake and export ADRs).
- **Native tool calling by a model (way C).** Noted for a future version: it would need the K2 chat template's support to be verified, tests on the K2 models and its own ADR, and it would build on the same code as ways A and B. ADR-004 left tool use as a non-goal.
- Backups, snapshots and their schedules.
- The sharing and licensing of the user's files, which are the user's own.
- A database, an index service or any hidden store.
- Network storage and syncing between machines.
- Permissions per expert (all experts have the same access).
- The installer and its questions.

---

## 5. Options considered

### Option A — Plain folders and readable files under one root (chosen)
Matches the designer's request for a directory tree of readable files, and keeps the user in control.

### Option B — Everything inside `$LLTH_HOME`, in a fixed place
Not chosen: the designer wants the user to choose where the files live. A default inside `$LLTH_HOME` that the user may move covers both.

### Option C — A database for memory and notes
Not pursued: the designer asked for a directory tree and readable files, and a database would hide the files from the user's own editor and file manager.

---

## 6. Amendment record

| Version | Date | Summary |
|---------|------|---------|
| v1.11 | 2026-11-07 | Drafted and reviewed, accepted by the designer. |
| v1.12 | 2026-11-07 | Amended after ADR-009 (export): the tree gains `user/preferences/templates/`, for the user's export styles and other templates, wherever a template helps (designer). Its subfolders are decided when it is built. No other decision changed. |
| v1.13 | 2026-11-07 | Editorial revision for publication. |
| v1.14 | 2026-11-08 | §8 (left for the build) removed: it listed details not yet decided, which is not a decision. |
| v1.15 | 2026-12-17 | §5 gains the settings schema: three files split by who writes them (`servers.json`, `app.json`, `state.json`) with their keys, `confirm_reach` values, defaults for a missing `state.json`, and a version key with strict reading for every JSON file LLTH reads from the root, the expert files included; §1 names the default root folder `data/` (ADR-013) (designer). |
| v1.16 | 2026-12-18 | §3 gains projects (`/project`), the commands `/remember`, `/note`, `/handoff`, `/delete` and `/move` with their kinds and the offer at `/clear`, how `confirm_reach.memory` applies, the file formats, and the start block sent to the model with its 1,000-token limit; `temperature_stop_c` is removed from `servers.json`; the tree gains `LLTH/run/` for the record of the server that LLTH started; `accessibility` gains `high_contrast` (designer). |
| v1.17 | 2026-12-18 | §6: way B failed its probe on the K2 3.7B experts (`DOC-IMPL-018`) and is not part of the first version; planning is deferred with it. The first version has the Confirm settings `ask` and `auto`; the design of planning is kept for a future version. Consequences and implementation notes updated. |
| v1.18 | 2026-12-18 | §2: the expert file lists the reply limit (`max_tokens`, ADR-005 §3). |
| v1.19 | 2026-12-19 | §6: how the code carries out a change: the root guard and the protected folders, write and append as kinds 1 and 2, a move as kind 2, the layout of the trash, the log, the caller naming memory or documents, and no undo command in the first version (designer). |
| v1.20 | 2026-12-29 | The experts and what they are told leave the root for the program; code creates the root; `app.json` gains `spelling`; the start block is part of the system message of ADR-005 §3. |
| v1.21 | 2026-12-29 | `LLTH/experts/` returns to the tree for the user's added or replacement experts, and the storage module refuses it. |
| v1.22 | 2026-12-30 | §3: how a memory file is named and how a repeated fact is treated. §6: a session is the open page (designer). |
| v1.23 | 2026-12-30 | §3: the start block's headings and limit, how a project is named, how notes and handoffs are drafted, what `/move` may do and when an index line is removed. §6: the domain of `/delete` and `/move` (designer). |
| v1.24 | 2026-12-30 | §6: the instruction shown while a change waits for approval is in Labradorite, so that it is easy to read (designer). |
