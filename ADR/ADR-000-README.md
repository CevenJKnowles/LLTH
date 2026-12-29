---
id: ADR-000
title: README | ADR
type: adr
status: accepted
version: v1.101
canonical: true
scope: llth
audience:
  - developer
  - maintainer
  - operator
created: "2026-10-23"
updated: "2026-12-30"
tags:
  - governance
  - adr
provenance:
  - human
  - Claude Opus 5.5 (assist)
  - Claude Sonnet 5.5 (assist)
  - Claude Sonnet 5.6 (assist)
---

# Architecture Decision Records (ADR)

This directory (`$LLTH_HOME/ADR/`) contains the canonical architecture and governance decisions for LLTH.

ADRs capture why a decision was made, so a sub-optimal decision can always be traced to its origin. No structural change may be implemented without a corresponding accepted ADR. Rules: `$LLTH_HOME/docs/governance/DOC-GOV-001-adr-policy.md`. Format and frontmatter: `$LLTH_HOME/docs/governance/DOC-GOV-002-documentation-standard.md`.

## Status vocabulary

| Status | Meaning |
|--------|---------|
| `reserved` | Number allocated for a planned ADR; no content yet |
| `draft` | Being written; not yet in force |
| `accepted` | Adopted and currently governing behaviour |
| `amended` | Governing current behaviour; one or more decisions revised — see Amendment record |
| `superseded` | Replaced entirely by a later ADR; no longer governing |

## Index

- **ADR-001 — llama.cpp as the Local Inference Engine**
  Path: `$LLTH_HOME/ADR/ADR-001-llama-cpp-as-local-inference-engine.md`
  Status: amended (v1.1)

- **ADR-002 — Native User-Space Install, No Docker, Localhost Only**
  Path: `$LLTH_HOME/ADR/ADR-002-native-user-space-install-no-docker-localhost-only.md`
  Status: amended (v1.4 — the web page answers only to `127.0.0.1` and `localhost`; location of the release binary added)

- **ADR-003 — llama.cpp Build Configuration**
  Path: `$LLTH_HOME/ADR/ADR-003-llama-cpp-build-configuration.md`
  Status: amended (v1.5 — the source build is the developer path; the installer provides the release binary)

- **ADR-004 — First-Round Model Selection and Benchmark Protocol**
  Path: `$LLTH_HOME/ADR/ADR-004-first-round-model-selection-and-benchmark-protocol.md`
  Status: amended (v1.8 — q4_0 cache variant, exploration phase, steward test, model 6 K2 Horizon 0.9B, the quality-test runner and run configurations, a largest-first run order, and a one-time no-execution exception for the round 1 Python check)

- **ADR-005 — Fleet Selection, Roles and Category Profiles**
  Path: `$LLTH_HOME/ADR/ADR-005-fleet-selection-roles-and-category-profiles.md`
  Status: amended (v1.10 — Writing at medium effort; experts the user can add or replace; Default and Job Search experts, expert files in the program, identity text; K2 3.7B steward and K2 MoVA specialist, no automatic routing; command `/mode`)

- **ADR-006 — Interface, a Local Web Page with an Expert Menu**
  Path: `$LLTH_HOME/ADR/ADR-006-interface-local-web-page-and-expert-menu.md`
  Status: amended (v1.25 — `/run`, `/test` and the syntax line; the approval instruction in Labradorite; a line names each change to the user's files, /confirm opens a menu; replies shown formatted from Markdown; a reply that reaches its limit shows a warning; local web page; Confirm has ask and auto in the first version, FastAPI and one HTML file, localhost only; the Confirm setting from ADR-007; document intake from ADR-008, with a drop or a file chooser; the export menu from ADR-009; depends on ADR-005)

- **ADR-007 — Storage and Memory, Directory Tree, Locations and Confirmation**
  Path: `$LLTH_HOME/ADR/ADR-007-storage-and-memory-directory-tree-and-confirmation.md`
  Status: amended (v1.24 — the approval instruction in Labradorite; start block, project names, drafts, `/move`; memory file names and repeats, a session is the open page; a folder for the user's added or replacement experts; LLTH's experts in the program, the root created by code, a spelling setting; how the code carries out a change (root guard, trash, log); way B failed its probe, so planning is deferred to a future version; one root with `LLTH/` and `user/`, a movable default location, readable settings in three files with a version key, expert access by the user's commands or approved proposals, manual, planning and automatic confirmation; depends on ADR-006)

- **ADR-008 — Document Intake, Conversion and Filing**
  Path: `$LLTH_HOME/ADR/ADR-008-document-intake-conversion-and-filing.md`
  Status: amended (v1.29 — dropping a file onto the window or a file chooser, a layered toolkit of free tools for .md, .docx, .pdf (text layer), .odt, .txt and .tex, OCR with Tesseract for scans and photographs (English only, a PDF read page by page, an editable review), conversion to Markdown with a JSON formatting file, review before filing, originals kept; depends on ADR-007)

- **ADR-009 — Export, Formats and the PDF Engine**
  Path: `$LLTH_HOME/ADR/ADR-009-export-formats-and-pdf-engine.md`
  Status: amended (v1.4 — export to PDF, DOCX, ODT and HTML with Pandoc and Typst, the browser's print as a fallback; depends on ADR-007 and ADR-008)

- **ADR-010 — Documentation Checks in Continuous Integration**
  Path: `$LLTH_HOME/ADR/ADR-010-documentation-checks-in-continuous-integration.md`
  Status: amended (v1.7 — one workflow and a standard-library script check the manifest, frontmatter, version agreement, identifiers, ADR structure, links, secrets and local paths)

- **ADR-011 — Python Project Layout, Tooling and Dependencies**
  Path: `$LLTH_HOME/ADR/ADR-011-python-project-layout-tooling-and-dependencies.md`
  Status: amended (v1.12 — `sandbox.py`; `memory.py`, `projects.py`, `notes.py`, `files.py`; `src/llth/` layout and the module table (`settings.py`, `thinking.py`, `storage.py`, `data_root.py` added), uv and `uv.lock`, dependencies without version limits, `httpx` for streaming, a `llth` console script)

- **ADR-012 — Code Checks in Continuous Integration**
  Path: `$LLTH_HOME/ADR/ADR-012-code-checks-in-continuous-integration.md`
  Status: amended (v1.7 — lint, format and tests with stand-ins on every push and pull request, no GPU and no model; pytest, ruff, every supported Python version provided by uv, a `code-check.yml` workflow)

- **ADR-013 — Installer, Downloads, Locations and First-Run Choices**
  Path: `$LLTH_HOME/ADR/ADR-013-installer-downloads-locations-and-first-run-choices.md`
  Status: amended (v1.13 — one folder, no `sudo`, every download pinned in one manifest and checked by SHA-256, four questions at installation; the tested llama.cpp release pin and its speed check)

- **ADR-014 — Release Versioning, Tags and Changelog**
  Path: `$LLTH_HOME/ADR/ADR-014-release-versioning-tags-and-changelog.md`
  Status: amended (v1.7 — version counting starts now; Semantic Versioning with the PEP 440 spelling in the package, a Keep a Changelog `CHANGELOG.md`, `0.0.N` until the first alpha, tags and GitHub Releases at releases and major updates)

- **ADR-015 — Code Verification in a Sandbox**
  Path: `$LLTH_HOME/ADR/ADR-015-code-verification-in-a-sandbox.md`
  Status: amended (v1.1 — memory limit for each process; Python only; syntax check, `/run` and `/test` in a `bwrap` sandbox with approval and limits)
