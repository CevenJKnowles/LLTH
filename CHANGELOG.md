# Changelog

All notable changes to LLTH are recorded in this file. The format follows [Keep a Changelog](https://keepachangelog.com/), and the version numbers follow [Semantic Versioning](https://semver.org/) (ADR-014).

## [Unreleased]

## [0.0.1] - 2026-12-18

First tagged version. The repository holds the architecture decisions, the benchmark evidence and the first part of the backend.

### Added

- **Architecture decision records** ADR-001 to ADR-014, with an index (ADR-000): the inference engine and its build, the model selection and benchmark protocol, the fleet and its experts, the interface, storage and memory, document intake, export, the documentation and code checks, the Python project layout, the installer and release versioning.
- **Benchmarks:** speed measurements of six open-weight models with llama.cpp, a blind quality test of 20 prompts, reasoning-effort probes and model swap times, with raw logs and a checksum manifest.
- **Backend of the first interface slice** (Python, FastAPI): settings and expert loaders, start and stop of `llama-server`, streamed chat, a local web application with routes for state, mode switching and chat, and the `llth` command. It has run against stand-in servers only; no model has run through it.
- **Documentation standard, ADR policy and developer guide,** and a documentation check that runs on every push and pull request.
- **Licences:** Apache-2.0 for code, CC BY-NC 4.0 for documentation and CC BY 4.0 for benchmark data.

[Unreleased]: https://github.com/CevenJKnowles/LLTH/compare/v0.0.1...HEAD
[0.0.1]: https://github.com/CevenJKnowles/LLTH/releases/tag/v0.0.1
