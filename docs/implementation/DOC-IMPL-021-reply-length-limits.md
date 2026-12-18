---
id: DOC-IMPL-021
title: Reply Length Limits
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
  - reply-length
  - limits
relationships:
  related:
    - ADR-005
    - ADR-006
    - DOC-IMPL-010
    - DOC-IMPL-015
    - DOC-IMPL-018
    - DOC-IMPL-020
provenance:
  - human
  - Claude Sonnet 5.5 (assist)
---

# Reply Length Limits

How long the replies of the K2 experts are in the recorded runs, and the rough limits that follow from them, 2026-12-18.

**Question.** A K2 model reasons before it answers, and nothing stops a reply that does not end. During the way B probe one request of the Administration expert (3.7B, medium effort) had generated more than 23,800 tokens after 17 minutes and was still running when the client gave up after 30 minutes, on a one-line request (`DOC-IMPL-018`). The first real run sent no limit (`DOC-IMPL-020`). What limit should each expert have?

**Result.** Rough limits per expert were set from the existing data (§3). **They are starting values. They are to be replaced after a proper test (§4).**

## 1. Method

- **Data:** the raw responses of the round 1 quality runs and the steward runs (`benchmarks/quality/k2-*`), the reasoning-effort probes (`DOC-IMPL-015`), the way B probe (`DOC-IMPL-018`) and the final blind scores of round 1 (`DOC-IMPL-010`).
- **Length of a reply:** the `completion_tokens` of the server's usage object, which counts reasoning and answer together.
- **Script:** `benchmarks/scripts/quality/reply_length_analysis.py` reads those files and prints the tables below. For each candidate limit it counts the round 1 replies that are longer and compares their mean score with the rest.
- **Limits of the data:** one sample per prompt and configuration; 20 prompts in round 1; seven prompts in the effort probes; round 1 was run at effort high only, with `max_tokens` 32,768.

## 2. Results

**Completion tokens per configuration:**

| Configuration | n | Median | 90th percentile | Longest |
|---|---|---|---|---|
| K2 0.9B, high | 20 | 1,652 | 2,543 | 24,008 |
| K2 3.7B, high | 20 | 1,662 | 13,810 | 23,137 |
| K2 3.7B, low (steward run) | 20 | 68 | 567 | 1,294 |
| K2 3.7B, medium (steward run) | 20 | 928 | 1,993 | 2,557 |
| K2 7B, high | 20 | 1,942 | 8,632 | 15,000 |
| K2 MoVA, high | 20 | 2,484 | 5,978 | 12,706 |

**Effort probes (seven prompts each), longest reply:** 3.7B low 2,421, medium 1,231, high 3,729; MoVA low 885, medium 1,437, high 3,582. **Way B probe:** longest reply 401 tokens (Writing) and 775 (Administration), apart from the request that did not finish.

**What a limit would cut in round 1** (effort high; mean blind score of the cut replies against the rest):

| Limit | 3.7B | MoVA | 7B | 0.9B |
|---|---|---|---|---|
| 4,000 | 6 cut, 3.17 (rest 3.07) | 7 cut, 3.86 (rest 3.69) | 4 cut, 2.25 (rest 3.38) | 2 cut, 1.00 (rest 1.89) |
| 8,000 | 3 cut, 2.67 (rest 3.18) | 2 cut, 3.50 (rest 3.78) | 3 cut, 2.33 (rest 3.29) | 2 cut, 1.00 (rest 1.89) |
| 16,000 | 1 cut, 2.00 (rest 3.16) | none | none | 2 cut, 1.00 (rest 1.89) |

- The longest replies of the small models scored low: the two longest of the 0.9B scored 1.0 and the longest of the 3.7B (23,137 tokens) scored 2.0.
- The long replies of MoVA were not worse than the others: 7 of its 20 replies were longer than 4,000 tokens and scored 3.86 on average. The longest (12,706 tokens) scored 4.0.
- **Waiting time** is the limit divided by the speed. MoVA generated 10.3 tokens/s in the first real run, so 8,000 tokens take about 13 minutes and 16,000 about 26. The 3.7B generated 55 to 60 tokens/s when cool, and 16 tokens/s while the GPU was throttled at 88 to 90 °C.

## 3. Limits set

The limit is one number per expert, in tokens for the whole reply (reasoning and answer). The reply stops when it is reached.

| Expert | Limit | Basis |
|---|---|---|
| Writing (3.7B, low) | 4,000 | Longest recorded at low effort: 1,294 (steward run) and 2,421 (probe) |
| Administration (3.7B, medium) | 6,000 | Longest recorded at medium effort: 2,557 (steward run) and 1,231 (probe); the request of the way B probe ran past 23,000 |
| Coding (MoVA, medium) | 8,000 | Longest recorded at medium effort: 1,437 (probe, seven prompts); the round 1 MoVA replies at high effort reached 12,706; two of 20 were longer than 8,000. The least supported value |
| Think (MoVA, high) | 16,000 | The longest round 1 reply was 12,706; no round 1 MoVA reply is cut |

## 4. To be replaced after a proper test

The values in §3 come from existing data and were not tested. A proper test is planned for a later version of LLTH. It is to cover:
- rerunning the prompts that a limit cuts, at each expert's own effort, and scoring them blind against the uncut reply;
- what `llama-server` does with a thinking budget (`--reasoning-budget`) that ends the reasoning and forces an answer, compared with a hard stop of the reply;
- reply lengths at low and medium effort on a larger prompt set, and the longest Coding reply;
- the length at which a reply is a repetition and not reasoning.

The record is KI-029 in `DOC-IMPL-001`.
