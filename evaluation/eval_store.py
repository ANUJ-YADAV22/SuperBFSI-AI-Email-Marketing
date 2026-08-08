"""
evaluation/eval_store.py
==========================
Two lightweight JSON-list stores, following the same convention as
tracker/email_tracker.py:

  • data/llm_traces.json  — one record per LLM call: which agent stage,
    how long it took, how big the prompt/response were. This is the
    "observability" half — is the pipeline slow, and where?

  • data/eval_scores.json — one record per generated email, scored against
    evaluation/rubric.py. This is the "quality" half — is the output
    actually good, and is it getting better or worse over time?

Both are gitignored (regenerated at runtime), same as the other data/*.json
artifacts in this repo.
"""

import json
import os
import time
from datetime import datetime, timezone

DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "data")
TRACE_FILE = os.path.join(DATA_DIR, "llm_traces.json")
SCORE_FILE = os.path.join(DATA_DIR, "eval_scores.json")


def _load(path: str) -> list:
    if os.path.exists(path):
        try:
            with open(path, "r") as f:
                return json.load(f)
        except (json.JSONDecodeError, OSError):
            return []
    return []


def _append(path: str, record: dict, max_records: int = 2000):
    os.makedirs(DATA_DIR, exist_ok=True)
    data = _load(path)
    data.append(record)
    # Keep the store bounded — this is a rolling observability log, not an
    # audit trail, so trim from the front once it gets large.
    if len(data) > max_records:
        data = data[-max_records:]
    with open(path, "w") as f:
        json.dump(data, f, indent=2)


# ── LLM call traces ─────────────────────────────────────────────────────────

def log_trace(stage: str, latency_ms: float, prompt_chars: int, response_chars: int,
               model: str, demo_mode: bool):
    _append(TRACE_FILE, {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "stage": stage,
        "latency_ms": round(latency_ms, 1),
        "prompt_chars": prompt_chars,
        "response_chars": response_chars,
        # crude but dependency-free token estimate (~4 chars/token in English)
        "prompt_tokens_est": round(prompt_chars / 4),
        "response_tokens_est": round(response_chars / 4),
        "model": model,
        "demo_mode": demo_mode,
    })


def load_traces() -> list:
    return _load(TRACE_FILE)


def trace_summary() -> dict:
    """Aggregate stats per agent stage — feeds the observability dashboard."""
    traces = load_traces()
    by_stage: dict = {}
    for t in traces:
        s = by_stage.setdefault(t["stage"], {"count": 0, "latencies": [], "tokens": 0})
        s["count"] += 1
        s["latencies"].append(t["latency_ms"])
        s["tokens"] += t.get("prompt_tokens_est", 0) + t.get("response_tokens_est", 0)

    summary = {}
    for stage, s in by_stage.items():
        lats = sorted(s["latencies"])
        n = len(lats)
        summary[stage] = {
            "count": s["count"],
            "avg_latency_ms": round(sum(lats) / n, 1) if n else 0,
            "p95_latency_ms": lats[int(n * 0.95) - 1] if n else 0,
            "total_tokens_est": s["tokens"],
        }
    return summary


# ── Rubric eval scores ──────────────────────────────────────────────────────

def log_score(result: dict):
    _append(SCORE_FILE, {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        **result,
    })


def load_scores() -> list:
    return _load(SCORE_FILE)


def score_summary() -> dict:
    """Overall + per-rule pass-rate summary — feeds the observability dashboard."""
    scores = load_scores()
    if not scores:
        return {"count": 0, "avg_score": 0.0, "rule_pass_rates": {}}

    avg = sum(s["score"] for s in scores) / len(scores)
    rule_totals: dict = {}
    for s in scores:
        for rule, passed in s.get("checks", {}).items():
            rt = rule_totals.setdefault(rule, [0, 0])
            rt[0] += int(bool(passed))
            rt[1] += 1

    rule_pass_rates = {
        rule: round(passed / total, 3) for rule, (passed, total) in rule_totals.items()
    }
    return {
        "count": len(scores),
        "avg_score": round(avg, 3),
        "rule_pass_rates": rule_pass_rates,
    }


class Timer:
    """Tiny context manager so call sites don't need `import time` themselves."""

    def __enter__(self):
        self._start = time.perf_counter()
        return self

    def __exit__(self, *exc):
        self.elapsed_ms = (time.perf_counter() - self._start) * 1000
