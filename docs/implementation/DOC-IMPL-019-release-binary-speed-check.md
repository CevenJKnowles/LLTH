---
id: DOC-IMPL-019
title: Release Binary Speed Check
type: implementation
status: active
version: v1.0
canonical: true
scope: llth
audience:
  - developer
  - maintainer
  - operator
created: "2026-12-18"
updated: "2026-12-18"
tags:
  - llth
  - benchmarks
  - llama-cpp
  - release-binary
relationships:
  related:
    - ADR-002
    - ADR-003
    - ADR-013
    - DOC-IMPL-006
provenance:
  - human
  - Claude Sonnet 5.5 (assist)
---

# Release Binary Speed Check

Speed of the official llama.cpp release build b13435 against the source build of ADR-003 on the two fleet models, 2026-12-18 (ADR-013 §4).

**Question.** ADR-013 §4 has the installer download the official release binary. A release binary is built for many GPUs and is not tuned to the reference machine (RTX 2060, compute capability 7.5). Does it load the two fleet models and generate as fast as the source build?

**Result.** All three criteria of the bar were met. Generation speed of the release binary was between 3.5% below and 2.5% above the source build in every cell.

## 1. Method

- **Binaries.**
  - Release: build 13435 (commit `0c93da0d7`), `llama-b13435-bin-ubuntu-cuda-12.8-x64.tar.gz` (243,208,307 bytes) and `cudart-llama-b13435-bin-ubuntu-cuda-12.8-x64.tar.gz` (594,379,621 bytes). Both SHA-256 values equal the digests in the GitHub release data. The three `cudart` libraries were copied beside the programs.
  - Source: build 11839 (commit `e1e3b2c40`), the build of ADR-003 for architecture 75.
  - A CUDA 13.5 variant of the release exists and was not tested.
- **Cells (16 per binary).** `llama-bench -p 512 -n 128 -r 3 -fa on -ctk q4_0 -ctv q4_0 -ngl 99`, at depth 0, 8,192, 16,384 and 32,768, for the K2 3.7B (Q5_K_M) and for the K2 MoVA (Q4_K_M, `-ncmoe 46 -ot attn_v_exps=CPU`). These are the round 1 settings (`DOC-IMPL-006`).
- **Order and conditions.** The release binary ran first (20:34 to 20:49), the source build second (20:53 to 21:07), each through `bench_wrap.sh` (stop at 92 °C), with 20 s between cells. The GPU was at 43 to 73 °C at the start of a cell. No browser was open. Driver 620.85.02.
- **Pass bar, written before the run:** (1) both models load and run with the `q4_0` cache and flash attention at all four depths; (2) generation speed no more than 10% below the same-day source build in any cell; (3) the round 1 gates hold (MoVA at least 8 tokens/s at 8K, the 3.7B at least 20).
- **Functional check of the release `llama-server`** (3.7B, `-c 34816`, `q4_0` cache): `/health` returned ok, `/props` reported build `b13435-0c93da0d7`, `n_ctx` 34,816 and one slot, and a chat request was answered.

## 2. Results

Generation speed in tokens/s (mean ± standard deviation over 3 repetitions):

| Model | Depth | Release b13435 | Source 11839 | Difference |
|---|---|---|---|---|
| K2 3.7B | 0 | 60.83 ± 0.40 | 60.08 ± 0.33 | +1.2% |
| | 8,192 | 37.71 ± 0.13 | 37.07 ± 0.27 | +1.7% |
| | 16,384 | 26.02 ± 0.09 | 25.62 ± 0.18 | +1.6% |
| | 32,768 | 15.26 ± 0.10 | 14.96 ± 0.15 | +2.0% |
| K2 MoVA | 0 | 9.89 ± 0.33 | 10.25 ± 0.65 | −3.5% |
| | 8,192 | 9.37 ± 0.66 | 9.60 ± 0.43 | −2.4% |
| | 16,384 | 8.12 ± 0.19 | 7.92 ± 0.18 | +2.5% |
| | 32,768 | 6.34 ± 0.13 | 6.37 ± 0.16 | −0.5% |

- **Criterion 1:** met. All 16 cells ran on both binaries (exit 0); the release binary detected `NVIDIA GeForce RTX 2060, compute capability 7.5`.
- **Criterion 2:** met. The largest shortfall is −3.5% (MoVA, depth 0), within that cell's spread (±0.33 and ±0.65).
- **Criterion 3:** met. MoVA at 8K generated 9.37 tokens/s and the 3.7B 37.71.
- **Prompt processing (pp512)** differed by −2.6% to +2.8% for the 3.7B. For MoVA it ranged from −22.9% (depth 0, release 195.9 ± 69.1) to +38.2% (depth 32,768, 148.7 against 107.5); the spread within a cell was up to 35% of the mean, and prompt speed is not part of the bar.
- **Peak GPU temperature:** 55 to 88 °C (release) and 60 to 88 °C (source), highest at MoVA depth 32,768.
- **Both builds were faster than in round 1** for the 3.7B on the day (source 60.08 against 55.08 tokens/s at depth 0). The cause was not determined.
- **First request on a new process.** The first chat request to the release `llama-server` generated 3 tokens at 0.2 tokens/s (about 15 s). The next two requests generated at 56.7 and 60.6 tokens/s. The cause was not determined.

## 3. Not tested

The CUDA 13.5 release, other GPUs and platforms, the minimum NVIDIA driver for CUDA 12.8, the release `llama-server` with the MoVA model, and the first-request delay on a machine without a GPU-code cache.

## 4. Raw data

`benchmarks/speed/2026-12-18_release-b13435_fleet-depth-matrix_kv-q4_0.log` and `benchmarks/speed/2026-12-18_source-build-11839_fleet-depth-matrix_kv-q4_0.log`; the script is `benchmarks/scripts/speed/release_binary_check.sh`. The project folder path in the logs was replaced by `$LLTH_HOME` on 2026-12-18. All three files are in `benchmarks/MANIFEST.sha256`.
