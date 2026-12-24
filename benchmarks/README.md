---
id: DOC-IMPL-007
title: Benchmark Logs and Scripts
type: implementation
status: active
version: v2.4
canonical: true
scope: llth
audience:
  - developer
  - maintainer
  - operator
created: "2026-10-27"
updated: "2026-12-18"
tags:
  - llth
  - benchmarks
  - logs
  - reproducibility
relationships:
  related:
    - DOC-IMPL-006
    - ADR-004
provenance:
  - human
  - Claude Sonnet 5.5 (assist)
---

# Benchmarks

The raw evidence behind every number in the project: the logs of each benchmark run, the per-prompt results of the quality test, and the scripts that produced them. The results and what they mean are in `DOC-IMPL-006` and the documents it lists.

```
benchmarks/
  README.md
  MANIFEST.sha256
  prompts.md                 the frozen quality-test prompt set (DOC-IMPL-008)
  prompts-verification.md    its verification and labels (DOC-IMPL-009)
  speed/                     raw llama-bench logs
  quality/                   run folders, scoring, effort probes, labels
  swap-time/                 model swap time data
  scripts/
    speed/                   run wrapper, sweeps, exploration and profile tests, log summariser
    quality/                 test runner, blinding and tally
    models/                  model download scripts
```

## What is here

| Item | What it is |
|---|---|
| `speed/*.log` | One log per run, named by date, model and test (for example `2026-10-24_gemma-4-26b-a4b_depth-matrix.log`). Logs are appended to, never overwritten, and failures and stopped runs stay in them |
| `quality/<model>_<config>/` | The quality test (ADR-004 §5, `DOC-IMPL-017`): one folder per run with one JSON file per prompt, a run header and the resumed-run headers |
| `quality/scoring/` | Round 1 blind scoring: the sealed key, the designer's scores and the final score set, each with its revealed results (`DOC-IMPL-010`) |
| `quality/effort-probes/` | Reasoning-effort probes: one folder per model with one raw server response per prompt and effort (`<prompt>_<effort>.json`), the probe's own log (`probe.log`) and the probe script as run (`DOC-IMPL-015`) |
| `quality/wayb-probe/` | Way B probe (`DOC-IMPL-018`): one raw server response per expert, task and seed (`<expert>/T<n>_s<k>.json`) and the run header with the system message; the script is `scripts/quality/wayb_probe.py` |
| `quality/toolcall-probe/` | Tool calling probe (`DOC-IMPL-022`): one file per expert, task and seed with every response of the sample, and the run headers; the script is `scripts/quality/toolcall_probe.py`. Its limits are in `DOC-IMPL-022` §3 |
| `quality/labels.csv`, `quality/load-tests.log` | The designer's easy/hard labels and the load tests of the run configurations |
| `speed/2026-12-18_*_fleet-depth-matrix_kv-q4_0.log` | Release binary speed check (`DOC-IMPL-019`): the llama.cpp release b13435 and the source build 11839 on the two fleet models, same day |
| `quality/first-run/` | First real run of the backend (`DOC-IMPL-020`): the raw lines of each chat and direct stream and the results of each check; `first-run-attempt-1/` holds the three files of the first attempt, which stopped at a client script error |
| `swap-time/` | Model swap time between the K2 3.7B and K2 MoVA: the watcher's event log (one JSON object per line) and the watcher script as run (`DOC-IMPL-016`) |
| `MANIFEST.sha256` | SHA-256 of every raw-evidence file in this folder |

## Reading a log

Each log is a sequence of blocks written by `scripts/speed/bench_wrap.sh`: a label, the start time, the exact command, the `llama-bench` result table, the peak GPU memory, temperature and free RAM during the run, and the end time. A block without result rows means the model did not load or the run was stopped by the safety limits (92 °C GPU temperature or 1,500 MiB free RAM).

To print every log as tables, from the project root:
```bash
python3 -I benchmarks/scripts/speed/summarize-benchmarks.py
```
Pass part of a log name (for example `round2`) to select logs.

## Integrity and edits after the runs

`MANIFEST.sha256` lists the SHA-256 of every raw-evidence file in this folder: the logs, the run folders, the scoring files, the probe data, the swap-time data, the scripts and `prompts.md`. To verify, from the project root:

```bash
sha256sum -c benchmarks/MANIFEST.sha256
```

Edits made after the runs:
- The logs were written with the machine's real folder paths, which were replaced by `$LLTH_HOME` on 2026-10-27. The same replacement was made in the run headers of the quality runs on 2026-11-05. No other field was changed.
- The runs used `prompts.md` with SHA-256 `8d5e4fa32e0285a8dd7423f2f9d3314da5983dfaf7f908be17fb6a017f732e1f`, recorded in each run header. The header of the file was edited on 2026-11-07. The 20 prompts are unchanged.
- On 2026-11-07 the logs moved to `speed/` and the scripts into `scripts/speed/`, `scripts/quality/` and `scripts/models/`. The paths inside the scripts were adjusted; the commands they run are unchanged. `quality_blind.py` is now v1.3: the sealed key `quality/scoring/key-quality-round1.json` stores the run folders as `$LLTH_HOME` paths, and the script resolves them.
- The titles of the two result files in `quality/scoring/` and two sentences in `quality/load-tests.log` were edited on 2026-11-07.
- In `quality/wayb-probe/` the project folder path in the responses was replaced by `$LLTH_HOME` on 2026-12-18. The sample `Administration/T1_s2.json` holds a note instead of a response (the request timed out). `wayb_probe.py` changed twice during the run (temperature reading; timeout handling); the manifest holds the final version.
- On 2026-12-18 the line that finds the project root (`LLTH_HOME`) in 11 scripts under `scripts/speed/` and `scripts/models/` was corrected from two folders up to three, because the 2026-11-07 move had left it pointing at `benchmarks/`. The commands the scripts run are unchanged; the manifest holds the new checksums.
- In `quality/first-run/` and `quality/first-run-attempt-1/` the project folder path was replaced by `$LLTH_HOME` on 2026-12-18. No other field was changed. The script `first_run_probe.py` was corrected after attempt 1 (the reading of a stream that stays silent); the manifest holds the final version.
- In the two logs of 2026-12-18 in `speed/` the project folder path was replaced by `$LLTH_HOME`. No other field was changed.
- The blind scoring sheet (the final answers under random labels) is not included. The answers are in the run folders and the label mapping is in the sealed key.

## Conditions and licences

Every result was measured on the reference machine described in the project README, with the conditions stated in each block. The scripts are licensed Apache-2.0 (`LICENSE`) and the logs CC BY 4.0 (`LICENSE-DATA`).
