---
id: ADR-013
title: Installer, Downloads, Locations and First-Run Choices
type: adr
status: amended
version: v1.13
canonical: true
scope: llth
audience:
  - developer
  - maintainer
  - operator
created: "2026-12-17"
updated: "2026-12-18"
tags:
  - llth
  - adr
  - installer
  - downloads
  - release
relationships:
  related:
    - ADR-002
    - ADR-003
    - ADR-004
    - ADR-005
    - ADR-006
    - ADR-007
    - ADR-008
    - ADR-009
    - ADR-011
    - DOC-IMPL-019
provenance:
  - human
  - Claude Opus 5.5 (assist)
  - Claude Sonnet 5.5 (assist)
---

# ADR-013 — Installer, Downloads, Locations and First-Run Choices

## Status

Amended (v1.13)

---

## 1. Context

The alpha release is the whole first version of ADR-005 to ADR-009, including OCR, in English only. A user who is not a developer must be able to get from an empty folder to a running LLTH. Today that path exists only on the reference machine, by hand: llama.cpp built from source (ADR-003), models downloaded with `curl` and checked with `sha256sum` (ADR-004 §2), the Python environment made with uv (ADR-011), and the settings and data folders written by hand.

Several accepted ADRs already assign work to an installer that does not exist: ADR-006 (the port chosen at installation), ADR-007 (the root location and how far automatic confirmation reaches), ADR-008 (Pandoc, pypdfium2, charset-normalizer, Tesseract and its language data inside LLTH's folder) and ADR-009 (Typst inside LLTH's folder). This ADR decides how that work is done.

### Decision drivers

- **One folder.** Everything LLTH installs lives in one folder and is removed by deleting it (ADR-002 §1). No `sudo`, no system packages, no changes to shell start-up files.
- **Verified downloads.** Every file fetched from the network is checked against a SHA-256 checksum recorded in the repository before it is used (ADR-004 §2).
- **Few questions.** The installer asks only what an accepted ADR leaves to the user.
- **Intended for any machine, tested on Linux.** The reference machine is Linux with an NVIDIA GPU. Other systems are intended, untested, and open to contributions. The fleet of ADR-005 is not reduced for weaker machines.
- **Offline after installation.** The installer is the only part of LLTH that uses the network.

### Rationale

Each component already has an official, versioned, checksummed distribution: llama.cpp publishes release binaries per platform and GPU backend with SHA-256 digests on GitHub; the models are files in their publishers' Hugging Face repositories with SHA-256 in the LFS metadata; uv installs Python and the locked dependencies; Pandoc and Typst publish release archives. An installer that downloads pinned versions of these, checks them and writes the first settings needs no compiler and no administrator rights.

---

## 2. Decision

### §1 Scope

The installer:

1. provides Python and LLTH's locked dependencies (ADR-011), including pypdfium2, charset-normalizer and the Tesseract wheel (ADR-008);
2. provides `llama-server` (§4);
3. downloads and verifies the two models of ADR-005 §4;
4. provides Pandoc, Typst and the English Tesseract language data;
5. asks the first-run questions (§7) and writes the answers to `LLTH/settings/` (ADR-007 §5);
6. creates the root and its directory tree (ADR-007 §2) and the pointer file (ADR-007 §1);
7. ends with a short summary: what was installed, where, the disk space used, and the command that starts LLTH (`llth`).

### §2 What it never does

No `sudo`, no system package manager, no writes outside `$LLTH_HOME` except to the root if the user moved it (ADR-007 §1), no edits to shell start-up files or `PATH`, no services or autostart entries, no telemetry.

### §3 Form

A thin start script, `install.sh`, does the minimum a shell can do without Python: it fetches uv into `$LLTH_HOME`, and uv provides Python. Everything else is a Python module of LLTH (`python -m llth.install`), so that the logic is written once, is tested in CI (ADR-012) and reads the same manifest on every platform. A Windows start script (`install.ps1`) is left to contributors.

### §4 llama.cpp

The installer downloads the **official llama.cpp release binary** for the machine (CUDA for NVIDIA on Linux and Windows, Metal on macOS, Vulkan otherwise), pinned to one release build and checked against GitHub's SHA-256 digest. **The pin tested on the reference machine is build b13435 for Linux with an NVIDIA GPU: `llama-b13435-bin-ubuntu-cuda-12.8-x64.tar.gz` with its `cudart-llama-b13435-bin-ubuntu-cuda-12.8-x64.tar.gz` archive, unpacked into `tools/llama.cpp/` (§8).** Building from source with ADR-003 remains the developer path. Choosing this amends ADR-002 §1 (location of the binary) and ADR-003 (its status as the only build).

**Speed check, passed (`DOC-IMPL-019`).** On the reference machine the pinned build was compared with the source build on the same day, on the K2 3.7B and the K2 MoVA with the `q4_0` cache at depth 0 to 32,768. Generation speed was between 1.2% and 2.0% above the source build for the 3.7B and between 3.5% below and 2.5% above it for MoVA. Any other build or variant is pinned only after the same check. **The CUDA 13.5 variant of the release exists (`llama-b13435-bin-ubuntu-cuda-13.5-x64.tar.gz`) and has not been tested.**

### §5 One manifest for every download

Every download is listed in one file in the repository, `install/manifest.json`: name, version, URL per platform, size and SHA-256. The installer downloads nothing that is not in the manifest. Updating a component means changing the manifest in a reviewed commit. Models are pinned to a Hugging Face commit revision, not to `main`.

### §6 Download behaviour

- Free disk space is checked before any download; the total is shown (about 25 GB for the two models, ADR-004 §1) and the user confirms once before the downloads start.
- Downloads are resumable and over HTTPS only. A file whose checksum does not match is deleted and fetched once more; a second mismatch stops the installer with a message naming the file. A file that is already present and matches is not fetched again.

### §7 Questions at installation

Four questions, each with a default that Enter accepts:

1. **Where the root lives** (ADR-007 §1). Default: `$LLTH_HOME/data/`.
2. **How far automatic confirmation reaches,** for memory and for documents separately (ADR-007 §6). Default: new files and notes only.
3. **The port of the page** (ADR-006). Default: 8765, checked as free; if taken, the next free port is offered.
4. **The English OCR model** (§12): `best` (more accurate, slower, 15.4 MB) or `fast` (faster, less accurate, 4.1 MB). Default: `best`.

`llama-server` keeps port 8080 (ADR-002 §2); the installer checks that it is free and reports if not. OCR is English only in the alpha, so no language is asked; the fourth question chooses only between the two English models.

### §8 Locations

`$LLTH_HOME` is the folder the user cloned or unpacked. Inside it:

| Path | Contents |
|---|---|
| `.venv/` | LLTH's virtual environment (ADR-011) |
| `tools/uv/`, `tools/python/` | uv and the Python it installs (`UV_PYTHON_INSTALL_DIR`, `UV_CACHE_DIR`) |
| `tools/llama.cpp/` | the release binary of §4 |
| `tools/pandoc/`, `tools/typst/`, `tools/tessdata/` | Pandoc, Typst, the English Tesseract data |
| `models/` | the models, by publisher and repository (ADR-002 §1) |
| `licences/` | the licence texts of every downloaded component (§10) |
| `data/` | the root, unless moved (ADR-007) |

### §9 Hardware check

The installer reads the GPU, its memory, the main memory and free disk space, and compares them with the reference machine. Below it, the installer warns and names what may fail (for example the specialist model not loading); it does not refuse and does not change the fleet. Values that depend on the hardware stay in `LLTH/settings/servers.json`.

### §10 Licences

The installer copies the licence text of each downloaded component into `licences/` and lists them in the summary, which meets ADR-008's rule that GPL notices ship with Pandoc.

### §11 Re-running, updating and removing

- Running the installer again repairs: it checks every file against the manifest and fetches only what is missing or wrong. The answers of §7 are kept unless the user asks to change them.
- An update is a new manifest (a new LLTH version) followed by a re-run.
- Removal is deleting `$LLTH_HOME`. If the root was moved outside it, the root stays, because it holds the user's files; the installer's summary says so.

### §12 Tesseract and its English data

- **Tesseract** comes from the `tesserocr` wheel, a locked Python dependency (ADR-011). The wheel bundles Tesseract and Leptonica and needs nothing installed on the system. It carries no language data.
- **The English model** comes from Tesseract's official data sets at a pinned tag, with its SHA-256 in the manifest, into `tools/tessdata/`: `eng.traineddata` from `tessdata_best` by default, or from `tessdata_fast` if the user chooses it (§7, question 4). Both are listed in the manifest. This replaces the `tessdata_fast` of ADR-008 §4a, which is amended to match.
- **Licences:** the wheel ships only its own licence. The licence texts of the libraries it bundles (Tesseract, Leptonica, libjpeg-turbo, libpng, libtiff, libwebp, JBIG-KIT) are fetched into `licences/` with the others (§10).

### §13 Typst

- **Typst** is the official release binary for the user's platform, pinned to one version and checked against the SHA-256 digest in the manifest, into `tools/typst/` (ADR-009 §4 item 6).
- **Offline:** LLTH points Typst's package folders into `$LLTH_HOME` (`TYPST_PACKAGE_PATH`, `TYPST_PACKAGE_CACHE_PATH`). The default export uses Pandoc's Typst template, which imports no packages, so exports need no network. A user template in `user/preferences/templates/` that imports a `@preview` package needs the network once to fetch it.

---

## 3. Consequences

### Positive

- One command turns an empty folder into a working LLTH, with no compiler, no administrator rights and nothing left outside the folder.
- Every downloaded byte is pinned and checked; the manifest is the single list of what LLTH fetches from the internet.
- The installer logic is Python, so it is tested in CI with the rest of the code.

### Negative

- About 25 GB of models plus several hundred MB of tools (the CUDA release archives alone are about 240 MB, plus about 590 MB of CUDA runtime if the machine needs it).
- A release binary is built for many GPUs and CPUs, not tuned to one (ADR-003 §3 and §4). Its speed on the reference machine matched the source build (`DOC-IMPL-019`). On that machine the first request after a start took about 15 s; the cause was not determined.
- Platforms other than Linux with an NVIDIA GPU are untested.

### Implementation notes

- Release assets checked on 2026-12-17 (build `b13435`): `llama-<build>-bin-ubuntu-cuda-12.8-x64.tar.gz` (243 MB), a matching `cudart-…` archive (594 MB), `ubuntu-vulkan-x64` (29 MB), `macos-arm64` (18 MB), `win-cuda-12.4-x64` (391 MB); each with a SHA-256 digest in the GitHub API. On the reference GPU (compute capability 7.5, driver 620.85.02) the pinned CUDA 12.8 build loaded its CUDA backend and ran the `q4_0` cache with flash attention at every depth tested (`DOC-IMPL-019`). Not checked: the lowest NVIDIA driver version that CUDA 12.8 needs, and the CUDA 13.5 variant (228 MB, with a 444 MB `cudart` archive).
- `tesserocr` 2.13.0 checked on 2026-12-17 by listing the Linux wheel without installing it: wheels for Linux, macOS and Windows, Python 3.10 to 3.15; Linux x86_64 wheel 5.6 MB; bundles `libtesseract` 5.5.4 and Leptonica; no language data. `eng.traineddata` sizes: `tessdata_fast` 4,113,088 bytes (tag 4.1.0, SHA-256 `7d4322bd2a7749724879683fc3912cb542f19906c83bcc1a52132556427170b2`), `tessdata_best` 15,400,601 bytes. Not checked: OCR running on the reference machine, the speed and accuracy difference between the two models on real scans, the licence texts of the bundled libraries.
- Typst checked on 2026-12-17 from its release page and source (v0.15.1, Apache-2.0): archives with SHA-256 digests for Linux x86_64 (`x86_64-unknown-linux-musl`, 17.5 MB, statically linked), Linux ARM, macOS (x86_64, arm64) and Windows (x64, arm64). The CLI writes tagged PDF by default and enforces PDF/A (1b to 4e) and PDF/UA-1 with `--pdf-standard`. Pandoc 3.11's default Typst template imports only its own local template. Not checked: a real export with the binary.
- The installed tree and the reference machine's development tree differ (`llama.cpp/build/bin/` against `tools/llama.cpp/`); `servers.json` carries the binary path, so code does not change.

### Related

- ADR-002 — Native User-Space Install, No Docker, Localhost Only
- ADR-003 — llama.cpp Build Configuration
- ADR-004 — First-Round Model Selection and Benchmark Protocol (§2, download and verification)
- ADR-005 — Fleet Selection, Roles and Category Profiles (§4, the two servers)
- ADR-006 — Interface (the port)
- ADR-007 — Storage and Memory (root, settings, confirmation reach)
- ADR-008 — Document Intake (the toolkit)
- ADR-009 — Export (Typst, Pandoc)
- ADR-011 — Python Project Layout, Tooling and Dependencies

---

## 4. Non-goals

- System packages, `.desktop` entries, services or autostart.
- Per-platform installers maintained by the project beyond `install.sh`.
- Other OCR languages and a language question (after the alpha).
- Choosing other models or quantisations at installation.
- Automatic updates.

---

## 5. Options considered

### P-1 Form (§3)

- **A. A shell start script, then a Python installer module (chosen).** Small shell surface, logic tested in CI, one manifest for all platforms.
- **B. One shell script for everything.** No Python needed before it runs, but harder to test, and Windows needs a second full script.
- **C. Python only.** The user installs Python and uv first; one more step before a non-developer can start.

### P-2 llama.cpp (§4)

- **A. Official release binary, pinned (chosen).** No compiler or CUDA toolkit on the user's machine; covers NVIDIA, AMD, Intel and Apple through the published backends. Needs a speed check and an ADR-002 and ADR-003 amendment.
- **B. Build from source on the user's machine (ADR-003).** Tuned to the machine and the same as the measurements, but needs a compiler, CMake and for NVIDIA the CUDA toolkit (the reference machine also needs `gcc-15`, KI-003); a build took about 15 minutes (KI-001).
- **C. A then B.** Release binary by default, source build offered as an option. More installer code for the alpha.

### P-3 Manifest (§5)

- **A. One `install/manifest.json` (chosen).**
- **B. Versions and checksums written in the installer code.** Fewer files, but every update is a code change.

### P-4 Download behaviour (§6)

- **A. As written: disk check, one confirmation, resume, one retry (chosen).**
- **B. No confirmation;** the download starts at once.

### P-5 Questions (§7)

- **A. The three questions with defaults (chosen).**
- **B. No questions;** defaults are written and the user edits `LLTH/settings/` later. Simpler, but ADR-007 says the user chooses at installation.

### P-6 Locations (§8)

- **A. As in the table (chosen).** Everything third-party under `tools/`, the models and root where ADR-002 and ADR-007 put them.
- **B. Python and uv in their usual user locations** (outside `$LLTH_HOME`). Shared with other projects, but removal is no longer one folder.

### P-7 Hardware check (§9)

- **A. Warn, never refuse (chosen).**
- **B. Refuse below the reference machine.**
- **C. No check.**

### P-8 Licences (§10)

- **A. Copy every licence text into `licences/` (chosen).**
- **B. Only the licences that require it (GPL).**

### P-9 Re-running and removal (§11)

- **A. Re-run repairs; update is a new manifest plus a re-run; removal is deleting the folder (chosen).**
- **B. Separate `update` and `uninstall` commands.** More code for the alpha.

### P-10 Tesseract (§12)

- **A. The `tesserocr` wheel with `tessdata_fast` English data.** Smallest (4.1 MB) and fastest; what ADR-008 named.
- **B. The wheel with `tessdata_best` English data.** More accurate, slower, 15.4 MB.
- **Chosen: B as the default, with A offered at installation** (§7, question 4).

### P-11 Typst (§13)

- **A. The pinned release binary, with its package folders inside `$LLTH_HOME` (chosen).**

---

## 6. Amendment record

| Version | Date | Summary |
|---------|------|---------|
| v1.12 | 2026-12-17 | Drafted and reviewed, accepted by the designer. |
| v1.13 | 2026-12-18 | §4: the pin tested on the reference machine (build b13435, CUDA 12.8) and the speed check result (`DOC-IMPL-019`); the CUDA 13.5 variant noted as untested; the speed-check requirement removed. Consequences and implementation notes updated. |
