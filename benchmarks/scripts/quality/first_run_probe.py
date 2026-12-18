"""First real run of llth (item 11 of the alpha plan): a client of the running app and its model server.

The designer starts `llth` (it loads the 3.7B onto the GPU). Start this script first or within a
second of that, so that the load time is observed. It talks to the app on 127.0.0.1:8765 and,
for the recorded facts, to llama-server on 127.0.0.1:8080. It starts and stops nothing.

Usage:
    python3 -I -B first_run_probe.py run OUT_DIR           the whole run
    python3 -I -B first_run_probe.py after-kill OUT_DIR    after `kill <pid>` of the model server
    python3 -I -B first_run_probe.py after-quit OUT_DIR    after Ctrl+C on llth
Options: --llth-port (8765), --llama-port (8080), --disconnect-after SECONDS (8).
"""

import argparse
import http.client
import json
import queue
import socket
import subprocess
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

LOAD_MARGIN = 1.5  # a load may take this many times the load_seconds of servers.json
IDLE_WITHIN_S = 5  # the model server must be idle this soon after the client leaves
THINK_CAP_S = 900  # longest wait for Think's reply through the app
WRITE_CAP_S = 300  # longest wait for a short reply through the app
FRANCE = "Reply with one short sentence: what is the capital of France?"
STORY = "Write a story of about 500 words about a lighthouse keeper."
ARITHMETIC = "What is 17 times 24? Answer with the number only."

results = []
results_file = None
out_dir = Path(".")
llth_port = llama_port = 0


def gpu_temp():
    try:
        r = subprocess.run(
            ["nvidia-smi", "--query-gpu=temperature.gpu", "--format=csv,noheader"],
            capture_output=True,
            text=True,
            check=True,
        )
        return round(float(r.stdout.strip()), 1)
    except (OSError, ValueError, subprocess.CalledProcessError):
        return None


def record(step, status, detail, **extra):
    """Keep and print one result line. status: PASS, FAIL, RECORD or SKIP."""
    row = {
        "step": step,
        "status": status,
        "detail": detail,
        "gpu_c": gpu_temp(),
        **extra,
    }
    results.append(row)
    print(f"[{status}] {step}: {detail}  (gpu {row['gpu_c']} C)", flush=True)
    if results_file is not None:
        results_file.write_text(json.dumps(results, indent=1), encoding="utf-8")


def call(port, method, path, body=None, timeout=30):
    """One JSON request. Returns (status, parsed body or text); status 0 means no connection."""
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}{path}",
        data=data,
        method=method,
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw, status = r.read().decode(), r.status
    except urllib.error.HTTPError as e:
        raw, status = e.read().decode(), e.code
    except OSError:
        return 0, None
    try:
        return status, json.loads(raw)
    except ValueError:
        return status, raw


def stream(port, path, body, cap_s, leave_after_s=None):
    """POST and read the answer line by line. Returns a dict with the lines and the timing.

    Stops at the end of the stream, after cap_s seconds, or leave_after_s seconds (the client
    closes the connection, as a browser tab would). A thread does the reading, so a long silence
    while the model thinks cannot break the connection.
    """
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=60)
    t0 = time.monotonic()
    try:
        conn.request(
            "POST", path, json.dumps(body), {"Content-Type": "application/json"}
        )
        resp = conn.getresponse()
    except OSError as error:
        conn.close()
        return {"status": 0, "error": f"no answer: {error}", "lines": []}
    out = {"status": resp.status, "lines": [], "first_line_s": None, "ended": False}
    if resp.status != 200:
        out["error"] = resp.read().decode()
        conn.close()
        return out
    conn.sock.settimeout(None)
    inbox = queue.Queue()

    def read():
        try:
            while True:
                line = resp.readline()
                inbox.put(line)
                if not line:
                    return
        except (OSError, ValueError, AttributeError, http.client.HTTPException):
            inbox.put(b"")

    threading.Thread(target=read, daemon=True).start()
    while True:
        elapsed = time.monotonic() - t0
        if elapsed > cap_s or (leave_after_s is not None and elapsed > leave_after_s):
            break
        try:
            line = inbox.get(timeout=0.5)
        except queue.Empty:
            continue
        if not line:
            out["ended"] = True
            break
        text = line.decode().rstrip("\n")
        if text:
            out["lines"].append(text)
            if out["first_line_s"] is None:
                out["first_line_s"] = round(time.monotonic() - t0, 2)
    out["total_s"] = round(time.monotonic() - t0, 2)
    try:  # shutdown sends the close to the server and wakes the reading thread
        conn.sock.shutdown(socket.SHUT_RDWR)
    except OSError:
        pass
    conn.close()
    return out


def save_lines(name, lines):
    (out_dir / name).write_text("\n".join(lines) + "\n", encoding="utf-8")


def llama_servers():
    """Command lines of the running llama-server processes."""
    r = subprocess.run(
        ["ps", "-eo", "pid,args"], capture_output=True, text=True, check=True
    )
    found = []
    for line in r.stdout.splitlines():
        parts = line.split(None, 2)
        if len(parts) >= 2 and parts[1].endswith("/llama-server"):
            found.append((int(parts[0]), line))
    return found


def slot_busy():
    status, slots = call(llama_port, "GET", "/slots", timeout=5)
    if status != 200 or not isinstance(slots, list) or not slots:
        return None
    return bool(slots[0].get("is_processing"))


def count_tokens(text):
    status, obj = call(llama_port, "POST", "/tokenize", {"content": text})
    return len(obj["tokens"]) if status == 200 else None


def prompt_tokens(messages):
    status, obj = call(llama_port, "POST", "/apply-template", {"messages": messages})
    return count_tokens(obj["prompt"]) if status == 200 else None


def check_reply(name, lines, messages):
    """Check the app's stream: text pieces, then one usage object. Returns (ok, detail, facts)."""
    try:
        events = [json.loads(line) for line in lines]
    except ValueError:
        return False, "a line is not JSON", {}
    if not events or "usage" not in events[-1]:
        return False, "the stream does not end with a usage object", {}
    pieces = events[:-1]
    if not pieces or any(
        set(e) != {"text"} or not isinstance(e["text"], str) for e in pieces
    ):
        return False, "the lines before usage are not all {'text': ...}", {}
    usage = events[-1]["usage"]
    if set(usage) != {"prompt_tokens", "completion_tokens"} or not all(
        isinstance(v, int) for v in usage.values()
    ):
        return False, f"unexpected usage object {usage}", {}
    text = "".join(e["text"] for e in pieces)
    facts = {"text_pieces": len(pieces), "usage": usage, "reply_chars": len(text)}
    text_tokens, expected_prompt = count_tokens(text), prompt_tokens(messages)
    facts.update(text_tokens=text_tokens, prompt_tokens_by_server=expected_prompt)
    problems = []
    if text_tokens is not None and usage["completion_tokens"] < text_tokens:
        problems.append("completion_tokens is below the token count of the text")
    if (
        expected_prompt is not None
        and abs(usage["prompt_tokens"] - expected_prompt) > 2
    ):
        problems.append("prompt_tokens differs from the server's count by more than 2")
    if problems:
        return False, "; ".join(problems), facts
    return True, f"{len(pieces)} text pieces, usage {usage}", facts


def direct_chunks(name, effort, max_tokens, messages):
    """Record the real chunk format of llama-server's stream (not through the app)."""
    body = {
        "messages": messages,
        "stream": True,
        "stream_options": {"include_usage": True},
        "max_tokens": max_tokens,
        "reasoning_effort": effort,
    }
    got = stream(llama_port, "/v1/chat/completions", body, cap_s=600)
    save_lines(name, got["lines"])
    keys, delta_keys, has_usage, has_timings = set(), set(), False, False
    for line in got["lines"]:
        if not line.startswith("data: ") or line == "data: [DONE]":
            continue
        chunk = json.loads(line.removeprefix("data: "))
        keys |= set(chunk)
        has_usage |= "usage" in chunk
        has_timings |= "timings" in chunk
        for choice in chunk.get("choices", []):
            delta_keys |= set(choice.get("delta", {}))
    return {
        "lines": len(got["lines"]),
        "chunk_keys": sorted(keys),
        "delta_keys": sorted(delta_keys),
        "usage_chunk": has_usage,
        "timings_chunk": has_timings,
        "done_marker": "data: [DONE]" in got["lines"],
        "first_line": got["lines"][0][:300] if got["lines"] else None,
        "last_lines": [line[:300] for line in got["lines"][-3:]],
    }


def step_start():
    t_first = None
    deadline = time.monotonic() + 180
    while time.monotonic() < deadline:
        status, state = call(llth_port, "GET", "/api/state", timeout=5)
        if status == 200:
            t_first, first = time.monotonic(), state
            break
        time.sleep(0.25)
    if t_first is None:
        record("1 start", "FAIL", "the app did not answer on its port within 180 s")
        return False
    state = first
    while state["loading"] is not None or not state["running"]:
        if state.get("error"):
            record("1 start", "FAIL", f"the model server failed: {state['error']}")
            return False
        if time.monotonic() - t_first > 180:
            record("1 start", "FAIL", "the model server was not running after 180 s")
            return False
        time.sleep(0.25)
        status, state = call(llth_port, "GET", "/api/state", timeout=5)
    if first["loading"] is None:
        record(
            "1 start",
            "RECORD",
            "the server was already running; load time not observed",
        )
        return True
    load = first["loading"]["elapsed"] + (time.monotonic() - t_first)
    total = first["loading"]["total"]
    ok = load <= LOAD_MARGIN * total
    record(
        "1 start",
        "PASS" if ok else "FAIL",
        f"running after {load:.1f} s (load_seconds {total}, limit {LOAD_MARGIN * total:.1f} s)",
        load_s=round(load, 1),
        expert=state["current"],
    )
    return True


def step_chat(step, messages, cap_s):
    body = {"messages": messages}
    got = stream(llth_port, "/api/chat", body, cap_s=cap_s)
    save_lines(f"{step.replace(' ', '_')}.ndjson", got["lines"])
    if got["status"] != 200:
        record(step, "FAIL", f"HTTP {got['status']}: {got.get('error')}")
        return None
    if not got["ended"]:
        record(
            step,
            "FAIL",
            f"no complete reply within {cap_s} s ({len(got['lines'])} lines)",
            lines=len(got["lines"]),
        )
        return None
    ok, detail, facts = check_reply(step, got["lines"], messages)
    record(
        step,
        "PASS" if ok else "FAIL",
        detail,
        first_line_s=got["first_line_s"],
        total_s=got["total_s"],
        **facts,
    )
    return got


def step_disconnect(leave_after_s):
    body = {"messages": [{"role": "user", "content": STORY}]}
    got = stream(
        llth_port,
        "/api/chat",
        body,
        cap_s=leave_after_s + 5,
        leave_after_s=leave_after_s,
    )
    if got["status"] != 200:
        record(
            "4 stop on disconnect", "FAIL", f"HTTP {got['status']}: {got.get('error')}"
        )
        return
    busy_at_leave = slot_busy()
    if busy_at_leave is None:
        record("4 stop on disconnect", "FAIL", "/slots gave no answer")
        return
    if not busy_at_leave:
        record(
            "4 stop on disconnect",
            "SKIP",
            "the reply had finished before the client left",
        )
        return
    t0 = time.monotonic()
    while time.monotonic() - t0 < 30:
        if slot_busy() is False:
            took = round(time.monotonic() - t0, 2)
            record(
                "4 stop on disconnect",
                "PASS" if took <= IDLE_WITHIN_S else "FAIL",
                f"the model server was idle {took} s after the client left (limit {IDLE_WITHIN_S} s)",
                idle_after_s=took,
            )
            return
        time.sleep(0.25)
    record(
        "4 stop on disconnect",
        "FAIL",
        "the model server was still busy 30 s after the client left",
    )


def step_swap():
    t0 = time.monotonic()
    status, state = call(llth_port, "POST", "/api/mode?key=think")
    if status != 200:
        record("5 swap", "FAIL", f"HTTP {status}: {state}")
        return
    total = state["loading"]["total"] if state["loading"] else None
    # While the swap runs: a second swap and a chat must be refused (check 7).
    s2, b2 = call(llth_port, "POST", "/api/mode?key=writing")
    s3, b3 = call(
        llth_port,
        "POST",
        "/api/chat",
        {"messages": [{"role": "user", "content": "hi"}]},
    )
    record(
        "7 refusals while loading",
        "PASS" if (s2, s3) == (409, 503) else "FAIL",
        f"second swap: HTTP {s2} {b2}; chat: HTTP {s3} {b3}",
    )
    while True:
        status, state = call(llth_port, "GET", "/api/state", timeout=5)
        if state and state.get("error"):
            record("5 swap", "FAIL", f"the model server failed: {state['error']}")
            return
        if state and state["running"]:
            break
        if time.monotonic() - t0 > 180:
            record("5 swap", "FAIL", "the new server was not running after 180 s")
            return
        time.sleep(0.25)
    load = round(time.monotonic() - t0, 1)
    procs = llama_servers()
    one_mova = len(procs) == 1 and "MoVA" in procs[0][1]
    ok = (total is None or load <= LOAD_MARGIN * total) and one_mova
    record(
        "5 swap",
        "PASS" if ok else "FAIL",
        f"Think running after {load} s (load_seconds {total}); llama-server processes: "
        f"{len(procs)}{'' if one_mova else ' (not exactly one MoVA): ' + ' | '.join(p[1][:90] for p in procs)}",
        load_s=load,
        pids=[p[0] for p in procs],
    )


def run(args):
    if not step_start():
        return
    msg = [{"role": "user", "content": FRANCE}]
    step_chat("2a chat, first request", msg, args.write_cap)
    step_chat("2b chat, second request", msg, args.write_cap)
    record(
        "3 chunk format, Writing, low effort",
        "RECORD",
        "see the facts",
        **direct_chunks("3_chunks_writing.ndjson", "low", 300, msg),
    )
    step_disconnect(args.disconnect_after)
    step_swap()
    think = [{"role": "user", "content": ARITHMETIC}]
    step_chat("6 chat with Think", think, args.think_cap)
    record(
        "3 chunk format, Think, high effort",
        "RECORD",
        "see the facts",
        **direct_chunks("3_chunks_think.ndjson", "high", 3000, think),
    )
    procs = llama_servers()
    if procs:
        print(
            f"\nOptional error-path check: kill {procs[0][0]}, then run the after-kill command."
        )
    print("Then press Ctrl+C in the llth terminal and run the after-quit command.")


def after_kill(_args):
    status, state = call(llth_port, "GET", "/api/state", timeout=5)
    record(
        "state after the model server was killed",
        "RECORD",
        f"HTTP {status}",
        running=state.get("running") if isinstance(state, dict) else None,
    )
    s, body = call(
        llth_port,
        "POST",
        "/api/chat",
        {"messages": [{"role": "user", "content": "hi"}]},
    )
    ok = s == 503 and "No model server is running" in json.dumps(body)
    record("7 chat with no model server", "PASS" if ok else "FAIL", f"HTTP {s}: {body}")


def after_quit(_args):
    procs = llama_servers()
    free = lambda port: call(port, "GET", "/health", timeout=2)[0] == 0
    ok = not procs and free(llama_port) and free(llth_port)
    record(
        "6 quit",
        "PASS" if ok else "FAIL",
        f"llama-server processes: {len(procs)}; model port free: {free(llama_port)}; "
        f"app port free: {free(llth_port)}",
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["run", "after-kill", "after-quit"])
    parser.add_argument("out_dir", type=Path)
    parser.add_argument("--llth-port", type=int, default=8765)
    parser.add_argument("--llama-port", type=int, default=8080)
    parser.add_argument("--disconnect-after", type=float, default=8)
    parser.add_argument("--write-cap", type=float, default=WRITE_CAP_S)
    parser.add_argument("--think-cap", type=float, default=THINK_CAP_S)
    args = parser.parse_args()
    out_dir, llth_port, llama_port = args.out_dir, args.llth_port, args.llama_port
    out_dir.mkdir(parents=True, exist_ok=True)
    results_file = (
        out_dir
        / {
            "run": "results.json",
            "after-kill": "results-after-kill.json",
            "after-quit": "results-after-quit.json",
        }[args.mode]
    )
    print(f"temperature at start: {gpu_temp()} C", flush=True)
    {"run": run, "after-kill": after_kill, "after-quit": after_quit}[args.mode](args)
    failed = [r["step"] for r in results if r["status"] == "FAIL"]
    print("\nFAILED: " + (", ".join(failed) if failed else "none"))
