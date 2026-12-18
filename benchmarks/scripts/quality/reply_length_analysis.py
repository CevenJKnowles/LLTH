"""Reply lengths of the K2 models in the recorded runs, and what a limit would cut (DOC-IMPL-021).

Reads the raw responses of the round 1 quality runs, the reasoning-effort probes and the way B
probe, and the final blind scores. Prints lengths per configuration and, for each candidate limit,
how many round 1 replies it would cut and their mean score. Reads files only.

Usage: python3 -I -B reply_length_analysis.py
"""

import csv
import json
import statistics as st
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
QUALITY = ROOT / "benchmarks" / "quality"
LIMITS = (2000, 4000, 8000, 12000, 16000, 20000)
ROUND1 = ("k2-3p7b_high", "k2-mova_high", "k2-7b_high", "k2-0p9b_high")


def percentile(values, p):
    values = sorted(values)
    return values[min(len(values) - 1, round(p * (len(values) - 1)))]


def tokens_of(path):
    """Completion tokens of one saved response, or None when the file holds no usage."""
    data = json.loads(path.read_text(encoding="utf-8"))
    usage = data.get("usage") or (data.get("response") or {}).get("usage")
    return usage["completion_tokens"] if usage else None


def lengths_per_configuration():
    print("Round 1 and steward runs (completion tokens: reasoning and answer together)")
    print(f"{'configuration':24}  n  median   p90   max")
    for folder in sorted(QUALITY.glob("k2-*")):
        values = [
            t
            for path in folder.glob("*.json")
            if path.name != "run-header.json" and (t := tokens_of(path)) is not None
        ]
        if values:
            print(
                f"{folder.name:24} {len(values):2} {st.median(values):7.0f} "
                f"{percentile(values, 0.9):5.0f} {max(values):5.0f}"
            )


def lengths_per_effort():
    print("\nReasoning-effort probes (DOC-IMPL-015): median and longest, by effort")
    for model in ("k2-3p7b", "k2-mova"):
        by_effort = {}
        for path in (QUALITY / "effort-probes" / model).glob("*.json"):
            effort = path.stem.rsplit("_", 1)[1]
            if (t := tokens_of(path)) is not None:
                by_effort.setdefault(effort, []).append(t)
        print(
            f"  {model}: "
            + ", ".join(
                f"{e} n={len(v)} median {st.median(v):.0f} max {max(v)}"
                for e, v in sorted(by_effort.items())
            )
        )
    print("\nWay B probe (DOC-IMPL-018): replies received")
    for expert in ("Writing", "Administration"):
        values = []
        for path in (QUALITY / "wayb-probe" / expert).glob("*.json"):
            if (t := tokens_of(path)) is not None:
                values.append(t)
        print(
            f"  {expert}: n={len(values)} median {st.median(values):.0f} max {max(values)}"
        )


def cuts():
    key = json.loads((QUALITY / "scoring" / "key-quality-round1.json").read_text())[
        "key"
    ]
    scores = {}
    with (QUALITY / "scoring" / "scores-quality-round1-final.csv").open(
        newline=""
    ) as f:
        for row in csv.DictReader(f):
            if row["score"].strip():
                scores[(row["prompt_id"], row["label"])] = float(row["score"])
    replies = []
    for prompt, labels in key.items():
        for label, config in labels.items():
            path = QUALITY / config / f"{prompt}.json"
            if config in ROUND1 and path.is_file() and (prompt, label) in scores:
                replies.append(
                    (config, prompt, tokens_of(path), scores[(prompt, label)])
                )
    print(
        f"\nWhat a limit would cut ({len(replies)} scored round 1 replies, effort high)"
    )
    for config in ROUND1:
        mine = [r for r in replies if r[0] == config]
        print(
            f"{config}: {len(mine)} replies, mean score {st.mean(r[3] for r in mine):.2f}"
        )
        for limit in LIMITS:
            over = [r for r in mine if r[2] > limit]
            rest = [r for r in mine if r[2] <= limit]
            over_text = f"{st.mean(r[3] for r in over):.2f}" if over else "-"
            rest_text = f"{st.mean(r[3] for r in rest):.2f}" if rest else "-"
            print(
                f"  limit {limit:6}: cuts {len(over):2}, their mean score {over_text:>5}, "
                f"the rest {rest_text}"
            )
    print("\nLongest replies:")
    for config, prompt, tokens, score in sorted(replies, key=lambda r: -r[2])[:6]:
        print(f"  {config} {prompt}: {tokens} tokens, score {score}")


if __name__ == "__main__":
    lengths_per_configuration()
    lengths_per_effort()
    cuts()
