---
id: DOC-IMPL-020
title: First Real Run of the Backend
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
  - backend
  - first-run
  - llama-server
relationships:
  related:
    - ADR-005
    - ADR-006
    - ADR-007
    - DOC-IMPL-002
    - DOC-IMPL-018
    - DOC-IMPL-019
provenance:
  - human
  - Claude Sonnet 5.5 (assist)
---

# First Real Run of the Backend

The first run of `llth` (`src/llth/`) against real `llama-server` processes, 2026-12-18. Until then the backend had run only against stand-in servers.

**Question.** Does the backend start the model server, stream a reply, stop generating when the client leaves, swap servers, refuse requests while loading, and shut down cleanly, and what does the real server's stream look like?

**Result.** All eight checks passed. The run also showed three gaps in the backend: the expert's reasoning effort is not sent, the reasoning stream is dropped, and no limit is set on the length of a reply.

## 1. Method

- **Code:** `src/llth/` as of commit `5b67c46` (unchanged since). `llth` started the K2 3.7B (S1) at launch with the settings in `data/LLTH/settings/` (`servers.json`: llama.cpp build 11839, port 8080; `app.json`: port 8765). There is no page (`static/index.html` does not exist), so the run used the API.
- **Client:** `benchmarks/scripts/quality/first_run_probe.py`, a script that talks to the app on port 8765 and, for the recorded facts, to `llama-server` on port 8080. It starts and stops nothing. The designer started `llth`, stopped the model server for one check and ended `llth` with Ctrl+C.
- **Pass bar, written before the run:**

| # | Check | Pass |
|---|---|---|
| 1 | Start | the app answers, the server is running; load time within 50% of `load_seconds` |
| 2 | Chat stream | `{"text": …}` lines, then one `{"usage": …}`; `prompt_tokens` within 2 of the server's count for the same messages (`/apply-template`, `/tokenize`); `completion_tokens` at least the token count of the text |
| 3 | Chunk format | recorded, not scored |
| 4 | Stop on disconnect | the model server idle within 5 s after the client closes the connection mid-reply |
| 5 | Swap | `/api/mode` to Think: running within 50% of its `load_seconds`; exactly one `llama-server` process, the MoVA one |
| 6 | Quit | no `llama-server` process left, ports 8080 and 8765 free |
| 7 | Refusals | a second swap and a chat while loading are refused (409, 503); a chat with no model server gets 503 |
| 8 | Logged, not scored | GPU temperature at each step; first against second request; reply lengths |

- **Conditions:** the machine and the build of `DOC-IMPL-006`. No browser or video application was running at the start. The GPU was at 41 to 56 °C during the run. The app sent no reasoning effort and no `max_tokens` (§3).
- **Attempt 1:** the first run stopped at the Think chat because the client script could not read a stream that stayed silent for more than 5 s. Its three raw files are in `benchmarks/quality/first-run-attempt-1/`. The script was corrected and the run repeated in full.

## 2. Results

| # | Result |
|---|---|
| 1 | The server of Writing (S1) was running 3.2 s after launch (`load_seconds` 6, limit 9.0 s). |
| 2 | First request 0.87 s to the first line and 0.98 s in total, 7 text pieces, usage 23 prompt and 56 completion tokens. Second request 0.33 s and 0.44 s, usage 23 and 26. The server's count for the prompt was 22 (the difference of 1 is within the tolerance). |
| 3 | See §3. |
| 4 | The model server was idle 0.25 s after the client closed the connection. |
| 5 | Think was running 10.4 s after the request (`load_seconds` 14) with one `llama-server` process (MoVA). |
| 6 | After Ctrl+C on `llth`: no `llama-server` process, ports 8080 and 8765 free. |
| 7 | While the swap loaded, a second `/api/mode` returned 409 (`A server swap is already running.`) and `/api/chat` returned 503 (`The model is loading.`). After the model server was stopped with `kill`, `/api/state` returned `running: false` and `/api/chat` returned 503 (`No model server is running.`). |

**Think chat through the app.** The prompt "What is 17 times 24? Answer with the number only." produced one text line (`408`) after 34.4 s, with usage 24 prompt and 355 completion tokens. The stream carried no line during the first 34 s. In the direct request of §3 the MoVA server generated 10.3 tokens/s.

## 3. The real stream

Recorded from `llama-server` (build 11839) with a direct streaming request (`stream_options.include_usage`), `3_chunks_writing.ndjson` and `3_chunks_think.ndjson`.

- **Order:** a chunk with `delta` `{"role": "assistant", "content": null}`; content chunks (`delta.content`) and, for Think, reasoning chunks (`delta.reasoning_content`) before them; a chunk with `finish_reason` `"stop"` and an empty `delta`; a chunk with `"choices": []` that carries `usage` and `timings`; `data: [DONE]`.
- **Chunk keys:** `choices`, `created`, `id`, `model`, `object`, `system_fingerprint`; the usage chunk adds `usage` (`completion_tokens`, `prompt_tokens`, `total_tokens`, `prompt_tokens_details.cached_tokens`) and `timings` (for example `prompt_n`, `prompt_per_second`, `predicted_n`, `predicted_per_second`, `cache_n`).
- **Writing, `reasoning_effort` low:** no reasoning chunks; reply `Paris.`, 4 completion tokens at 59.5 tokens/s.
- **Think, `reasoning_effort` high:** 20 reasoning chunks (74 characters) and then the content `408`; 24 completion tokens at 10.3 tokens/s. The text `</ifm|think>` appears in neither field.
- **Usage counts the reasoning.** In the first chat the app's usage object reported 56 completion tokens for a reply of 7 text tokens.

## 4. Gaps in the backend

1. **The expert's effort is not sent.** `src/llth/chat.py` builds the request without `reasoning_effort`, so every expert runs at the server's default. The same question to Think took 355 completion tokens through the app (no effort) and 24 tokens in a direct request with `reasoning_effort` high; one sample each.
2. **The reasoning is dropped.** `chat.py` yields only `delta.content`. During the 34 s of Think's reasoning the stream was empty, so the waiting line of ADR-006 has nothing to show.
3. **No limit on reply length.** The request sets no `max_tokens`.

## 5. Not tested

The release binary through `llth` (`binary` in `servers.json` is the source build), the page, the Esc key, a Think reply of several thousand tokens through the app, an interrupted swap, and the effort of each expert.

## 6. Raw data

`benchmarks/quality/first-run/`: the raw lines of each chat and each direct stream (`*.ndjson`), `results.json`, `results-after-kill.json` and `results-after-quit.json`. The project folder path in the files was replaced by `$LLTH_HOME` on 2026-12-18; no other field was changed. The script is `benchmarks/scripts/quality/first_run_probe.py`. All files are in `benchmarks/MANIFEST.sha256`.
