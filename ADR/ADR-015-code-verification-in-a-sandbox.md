---
id: ADR-015
title: Code Verification in a Sandbox
type: adr
status: amended
version: v1.1
canonical: true
scope: llth
audience:
  - developer
  - maintainer
  - operator
created: "2026-12-30"
updated: "2026-12-30"
tags:
  - llth
  - adr
  - code
  - security
  - sandbox
relationships:
  related:
    - ADR-002
    - ADR-006
    - ADR-007
    - ADR-011
    - DOC-GOV-001
provenance:
  - human
  - Claude Sonnet 5.6 (assist)
---

# ADR-015 — Code Verification in a Sandbox

## Status

Amended (v1.1)

---

## 1. Context

The experts write code, and nothing in LLTH shows whether that code is correct. Code from a model can be wrong, and it can do harm when run: delete files, read private data or use the network. Verification therefore has three levels (a syntax check, a run with examples, and tests written by the model), and every run happens in a sandbox with the user's approval and fixed limits.

### Decision drivers

- **Nothing runs without the user's approval.**
- **Model-written code reaches none of the user's files and no network.**
- **A run always ends:** time, memory and output are bounded.
- **Nothing new to install** on a Linux system that already has `bubblewrap` and Python.

### Rationale

`bubblewrap` (`bwrap`) builds an isolated view of the system from Linux namespaces without root rights. The sandbox names what the program may see, so that anything not named is absent. A syntax check parses the code without running it and needs no sandbox.

---

## 2. Decision

### §1 Languages and levels

Only Python is verified. A code block counts as Python when its opening fence names `python` or `py`.

| Level | What happens | Runs code | Started by |
|---|---|---|---|
| 1 Syntax | The block is parsed with `ast.parse` | No | Automatically |
| 2 Run | The block runs as written, with whatever examples it contains | Yes | `/run` |
| 3 Tests | The current expert writes tests for the block, and the tests run with it | Yes | `/test` |

### §2 Syntax check

Every Python block in a finished reply is checked. A line under the block states the result, `Syntax: OK` or the line number and the error.

### §3 `/run` and `/test`

- **`/run`** takes a Python block from the last reply. With several blocks, a menu chooses one.
- **`/test`** takes a block the same way. The current expert writes tests that use only the standard library. The tests are shown in the chat before anything runs.
- Both wait for approval, as a file change does (ADR-007 §6).
- **Running code always asks,** whatever `/confirm` is set to.
- **Esc stops a running program.**
- With no Python block in the last reply, a note says so.

### §4 Sandbox

The program runs with `bwrap` and the system Python (`/usr/bin/python3 -I -S`), with:

- the system's `/usr`, read-only, for the interpreter and its libraries;
- the standard library only, without installed packages;
- an empty temporary folder, which is discarded after the run;
- no network, no home folder, none of the user's files and an empty environment;
- no input.

**LLTH never runs model-written code outside the sandbox.**

### §5 Limits

| Limit | Value |
|---|---|
| Time | 10 seconds |
| Memory | 512 MB for each process |
| Output kept | The first 10,000 characters |
| Temporary folder | 64 MB |
| Processes and threads | 64 |

A run that reaches the time limit is stopped, with every process it started.

### §6 Result

The output, the errors and how the run ended (finished, failed or stopped at a limit) are shown in the chat and join the conversation, so that the user can ask the expert for a correction.

### §7 Without a sandbox

Where `bwrap` or `/usr/bin/python3` is missing, or the sandbox cannot start (as on macOS and Windows), only the syntax check is available, and the page says so.

---

## 3. Consequences

### Positive

- A reply's code can be checked, run and tested without leaving the page.
- Model-written code cannot reach the user's files or the network.

### Negative

- **The sandbox relies on the Linux kernel.** A kernel flaw could let a program out of it.
- **Code that needs installed packages, files, input or the network cannot be run.**
- **Passing tests do not prove correctness:** the same model wrote the code and the tests.
- **The syntax check uses LLTH's own Python,** which can differ in version from the system Python that runs the code.
- Some Linux distributions restrict the namespaces `bwrap` needs; there only the syntax check is available.

### Implementation notes

- `/run` and `/test` are listed in ADR-006 §3, and the module `sandbox.py` in ADR-011 §1.
- Memory and process limits are set with `prlimit`, the temporary folder's size with `bwrap --size`, and the time limit by LLTH.
- On the reference system (`bwrap` 0.13.1, Linux 6.18), a sandboxed program had no network, home folder or environment variables of the user, the temporary folder stopped at 64 MB, the process limit held and a timed-out program left no process behind (2026-12-30).
- Tests that need the sandbox are skipped where it cannot start (ADR-012).

### Related

- ADR-002 (install and network policy), ADR-006 (interface), ADR-007 (approval), ADR-011 (project layout)

---

## 4. Non-goals

- Languages other than Python.
- Running code from documents or files.
- Installing packages for a run.
- Sandboxing models or `llama-server` (ADR-002).

---

## 5. Options considered

| Option | Result |
|---|---|
| `bwrap` | **Chosen:** no root rights, no daemon, nothing to build |
| A container engine | Rejected: ADR-002 excludes Docker, and a daemon is more than a run needs |
| A subprocess with resource limits only | Rejected: the program could read every file of the user and use the network |

---

## 6. Amendment record

| Version | Date | Change |
|---|---|---|
| v1.0 | 2026-12-30 | Drafted and reviewed, accepted by the designer. |
| v1.1 | 2026-12-30 | §5: the memory limit holds for each process, not for the run as a whole (designer). |
