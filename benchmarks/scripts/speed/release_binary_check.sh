#!/usr/bin/env bash
# Speed check of one llama.cpp binary on the two fleet models (ADR-013 section 4, item 10d).
# Usage: bash release_binary_check.sh BIN_DIR TAG
#   BIN_DIR  folder that holds llama-bench (the source build or the unpacked release)
#   TAG      short name for the log file, for example source-build-11839 or release-b13435
# Cells as in round 1: llama-bench -p 512 -n 128 -r 3 -fa on, q4_0 cache, depth 0, 8192, 16384, 32768,
# K2 3.7B Q5_K_M (-ngl 99) and K2 MoVA (-ncmoe 46, attn_v_exps on the CPU). Run with bash (not zsh).
S="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LLTH_HOME="${LLTH_HOME:-$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)}"
BIN_DIR="$1"; TAG="$2"
if [ -z "$BIN_DIR" ] || [ -z "$TAG" ] || [ ! -x "$BIN_DIR/llama-bench" ]; then
  echo "usage: bash $0 BIN_DIR TAG  (BIN_DIR must contain an executable llama-bench)"; exit 2
fi
# The release archive keeps its shared libraries beside the programs.
export LD_LIBRARY_PATH="$BIN_DIR${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
B="$BIN_DIR/llama-bench"
M3=$LLTH_HOME/models/IFM/K2-Horizon-3.7B-GGUF/K2-Horizon-4B-Q5_K_M.gguf
MM=$LLTH_HOME/models/IFM/K2-Horizon-MoVA-36B-A4B-GGUF/K2-Horizon-MoVA-36B-A4B-Q4_K_M.gguf
LOG=$LLTH_HOME/benchmarks/speed/2026-12-18_${TAG}_fleet-depth-matrix_kv-q4_0.log

run() {  # label model depth extra-args...
  local label="$1" model="$2" depth="$3"; shift 3
  bash "$S/bench_wrap.sh" "$label" "$LOG" -- "$B" -m "$model" -p 512 -n 128 -r 3 -fa on -ctk q4_0 -ctv q4_0 -ngl 99 "$@" -d "$depth" -o md
  sleep 20
}

echo "### binary $TAG: $("$BIN_DIR/llama-bench" --version 2>&1 | head -2 | tr '\n' ' ')" | tee -a "$LOG"
for depth in 0 8192 16384 32768; do
  run "K2-Horizon-3.7B Q5_K_M  KV=q4_0  ngl=99  depth=${depth}  binary=${TAG}" "$M3" "$depth"
done
for depth in 0 8192 16384 32768; do
  run "K2-Horizon-MoVA-36B-A4B Q4_K_M  KV=q4_0  ncmoe=46  override-tensor=attn_v_exps=CPU  depth=${depth}  binary=${TAG}" "$MM" "$depth" -ncmoe 46 -ot attn_v_exps=CPU
done
echo "ALL DONE" | tee -a "$LOG"
