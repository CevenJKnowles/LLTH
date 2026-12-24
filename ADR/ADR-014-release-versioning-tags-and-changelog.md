---
id: ADR-014
title: Release Versioning, Tags and Changelog
type: adr
status: amended
version: v1.7
canonical: true
scope: llth
audience:
  - developer
  - maintainer
  - operator
created: "2026-12-18"
updated: "2026-12-24"
tags:
  - llth
  - adr
  - versioning
  - release
  - changelog
relationships:
  related:
    - ADR-010
    - ADR-011
    - ADR-012
    - DOC-GOV-001
    - DOC-GOV-002
provenance:
  - human
  - Claude Sonnet 5.5 (assist)
  - Claude Sonnet 5.6 (assist)
---

# ADR-014 — Release Versioning, Tags and Changelog

## Status

Amended (v1.7)

---

## 1. Context

The documents of the repository carry versions, and every ADR carries an amendment record, so the iterations of the documentation are visible. The software has no version history. `pyproject.toml` states `version = "0.0.0"`, `CITATION.cff` has no `version` or `date-released`, and the repository has no tag and no changelog. A reader cannot see from the repository that the software moves in steps.

### Decision drivers

- **Iteration is visible.** The tags, the Releases page and a changelog show the steps with dates.
- **Recognised standards.** Semantic Versioning 2.0.0 for the numbers, PEP 440 for how Python tools spell them, Keep a Changelog for the changelog, and Conventional Commits, which the commit history already follows.
- **Light.** The aim is clear signalling, not process. Nothing is automated in the alpha.
- **One source of truth** for the number, so that no two files disagree.

### Rationale

A tag marks a point in the history, a changelog says in words what changed, and a GitHub Release publishes both. Semantic Versioning is the convention readers expect, and PEP 440 is what the Python packaging tools (uv among them) read, so the two together cover the repository and the package.

---

## 2. Decision

### §1 Counting starts now

Version counting for the software starts with the acceptance of this ADR.

### §2 Light signalling

Tags and GitHub Releases are made at releases and at major updates. Smaller iterations are recorded only in the changelog, under Unreleased. LLTH has no release automation in the alpha: the designer tags, and the changelog is written by hand.

### §3 The numbering

Version numbers follow Semantic Versioning 2.0.0: `MAJOR.MINOR.PATCH`, with `0.y.z` while LLTH is in initial development. Patch numbers `0.0.N` count the milestones before the first alpha. Pre-releases of `0.1.0` are `a`, `b` and `rc` in `pyproject.toml` (PEP 440: `0.1.0a1`, `0.1.0b1`, `0.1.0rc1`) and `-alpha.N`, `-beta.N` and `-rc.N` in the git tag (`v0.1.0-alpha.1`). `1.0.0` is reserved for the first stable release and is not scheduled here.

### §4 One source of truth

The number is defined once, in `pyproject.toml`. The code reads it from the installed package metadata and defines it nowhere else. `CITATION.cff` carries `version` and `date-released`, set in the same commit as the tag.

### §5 The changelog

`CHANGELOG.md` at the repository root follows Keep a Changelog: a section Unreleased, then one dated section per version, newest first, with the entries grouped as Added, Changed, Deprecated, Removed, Fixed and Security. Entries are written by hand from the history of Conventional Commits. The file keeps the name `CHANGELOG.md` and, like the root `README.md`, is exempt from the frontmatter and naming rules of `DOC-GOV-002`; the standard and `check_docs.py` are amended accordingly.

### §6 What gets a tag and a Release

A **release** is an alpha, beta, release-candidate or stable version of the software. A **major update** is a milestone that the designer names: a finished stage of the work or a new capability a user can see. Each of the two gets:

1. the new number in `pyproject.toml` and `CITATION.cff`, in the commit that the tag points to;
2. a changelog section dated the day of the tag;
3. an annotated tag `vX.Y.Z` (with the pre-release suffix of §3);
4. a GitHub Release whose notes are that changelog section.

All other changes appear only under Unreleased.

### §7 The first tag

The first tag is `v0.0.1`, on the commit that adds `CHANGELOG.md` and the `version` of `CITATION.cff`. Its changelog section summarises the contents of the repository on that date.

---

## 3. Consequences

### Positive

- The iterations of the software are visible from the tags, the Releases page and the changelog.
- The formats are standard, so tools and readers recognise them.
- The number lives in one file, and nothing is generated that could fail to run.

### Negative

- **The changelog is written by hand** and can lag behind the code.
- **Two version systems exist:** the `version` of a document or ADR and the version of the software are independent. The settings files carry their own format version (ADR-007 §5), which is also independent.
- **Tag and package spelling differ** for pre-releases (`v0.1.0-alpha.1` and `0.1.0a1`).
- **`0.0.N` tags precede any working software.**
- **Tagging is a manual step,** done by the designer.

### Implementation notes

- `pyproject.toml` states `0.0.0` and the repository has no tag.
- `check_docs.py` requires frontmatter and an id-based file name on every tracked Markdown file except `README.md`.

### Related

- ADR-010 — Documentation Checks in Continuous Integration
- ADR-011 — Python Project Layout, Tooling and Dependencies
- ADR-012 — Code Checks in Continuous Integration
- `DOC-GOV-001` — ADR Policy
- `DOC-GOV-002` — Documentation Standard

---

## 4. Non-goals

- Release automation, generated changelogs or generated version bumps.
- Signed tags and publishing the package to a package index.
- The version numbers of documents, ADRs and settings files.
- Deciding when `1.0.0` is reached.

---

## 5. Options considered

### P-1 Numbering (§3)

- **A. Semantic Versioning with the PEP 440 spelling in the package (chosen).** The convention readers expect, and what the Python tools read.
- **B. Calendar versioning (year.month.counter).** Shows when, not what kind of change.
- **C. A plain counter.** Simplest, and says nothing about compatibility or maturity.

### P-2 Source of the number (§4)

- **A. `pyproject.toml` only, read from the package metadata (chosen).**
- **B. Also a `__version__` in `src/llth/__init__.py`.** Convenient, but a second definition that can disagree.

### P-3 The changelog file (§5)

- **A. `CHANGELOG.md`, exempt from the naming and frontmatter rules like `README.md` (chosen).** The name readers and GitHub expect. It needs an amendment of `DOC-GOV-002` and a small change to `check_docs.py`.
- **B. Named by the documentation standard (an id of the implementation area and a kebab-case title), with frontmatter.** No change to the standard or the checker, but the name is not the convention and GitHub does not recognise it.

### P-4 What gets a tag and a Release (§6)

- **A. Releases and named major updates (chosen).**
- **B. Every iteration.** More signalling and more work for each one.
- **C. Only alpha, beta and stable versions.** Fewer tags; long gaps between visible steps.

### P-5 The first tag (§7)

- **A. `v0.0.1` on the commit that adds the changelog (chosen).** Counting starts with this ADR, as §1 says.
- **B. No tag until `0.1.0a1`.** Leaves the history without a version until a working slice exists.
- **C. `v0.0.1` on the current commit, with the changelog written later.** A tag with no notes.

---

## 6. Amendment record

| Version | Date | Summary |
|---------|------|---------|
| v1.6 | 2026-12-18 | Drafted and reviewed, accepted by the designer. |
| v1.7 | 2026-12-24 | §3: patch numbers `0.0.N` count the milestones before the first alpha. |
