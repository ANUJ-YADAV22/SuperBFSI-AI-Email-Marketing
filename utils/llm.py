import os
import time
import requests
from dotenv import load_dotenv

from evaluation.eval_store import log_trace

load_dotenv()

# ── Model name: update this if you are running a different model ──────────────
# Common names: "llama3", "llama3.2", "llama3:8b", "mistral", "gemma:7b"
# Run  `ollama list`  in your terminal to see what models you have installed.
OLLAMA_MODEL = "llama3.2"   # ← change this to match your installed model

# ── Demo mode ───────────────────────────────────────────────────────────────
# When DEMO_MODE=true (see .env.example), every LLM call returns a realistic
# canned response instead of hitting a local Ollama server. This lets anyone
# clone the repo and try the full UI/pipeline with zero setup — no GPU, no
# Ollama install, no wait — which is the point during a demo or interview.
# Real inference is a one-line env-var flip away.
DEMO_MODE = os.getenv("DEMO_MODE", "false").strip().lower() == "true"

_DEMO_EMAIL = """Subject: A Financial Plan Built Around You

Hi {{name}},

Managing money while juggling everything else in life is hard — and generic
advice rarely fits your actual situation.

That's why we designed {{product}} specifically for people in your stage of
life: clear terms, fast approval, and a plan that adapts as your needs change.

Ready to see what it looks like for you? Takes 2 minutes, no obligation.

[ Get My Personalised Plan → ]

Warm regards,
SuperBFSI Team
"""


def query_ollama(prompt: str, model: str = OLLAMA_MODEL, stage: str = "unknown") -> str:
    """
    Send a prompt to Ollama and return the response text.
    In DEMO_MODE, returns a realistic canned email instead (no Ollama needed).
    Raises a clear RuntimeError if Ollama is not running or returns an error.

    `stage` identifies which part of the agent pipeline made this call
    (e.g. "personalisation", "segment_email", "qa") — every call, demo or
    real, is timed and logged to data/llm_traces.json so the Eval &
    Observability dashboard can show per-stage latency, not just "the LLM
    was called N times".
    """
    start = time.perf_counter()

    if DEMO_MODE:
        response_text = _DEMO_EMAIL
    else:
        response_text = _query_ollama_live(prompt, model)

    latency_ms = (time.perf_counter() - start) * 1000
    try:
        log_trace(
            stage=stage,
            latency_ms=latency_ms,
            prompt_chars=len(prompt),
            response_chars=len(response_text),
            model=model,
            demo_mode=DEMO_MODE,
        )
    except Exception:
        # Observability must never be able to break the actual campaign send.
        pass

    return response_text


def _query_ollama_live(prompt: str, model: str) -> str:
    url  = "http://localhost:11434/api/generate"
    data = {"model": model, "prompt": prompt, "stream": False}

    try:
        resp = requests.post(url, json=data, timeout=300)
    except requests.exceptions.ConnectionError:
        raise RuntimeError(
            "❌ Cannot connect to Ollama.\n"
            "Make sure Ollama is running:  ollama serve\n"
            "Then pull a model:            ollama pull llama3.2\n"
            "Or set DEMO_MODE=true in .env to try the app without Ollama."
        )

    try:
        body = resp.json()
    except Exception:
        raise RuntimeError(
            f"❌ Ollama returned non-JSON response (HTTP {resp.status_code}):\n{resp.text[:500]}"
        )

    # Ollama returns {"error": "..."} when the model is not found or other issues
    if "error" in body:
        raise RuntimeError(
            f"❌ Ollama error: {body['error']}\n\n"
            f"Fix: run  `ollama list`  to see installed models, then update\n"
            f"OLLAMA_MODEL in utils/llm.py to match one of them.\n"
            f"To download llama3.2:  ollama pull llama3.2"
        )

    if "response" not in body:
        raise RuntimeError(
            f"❌ Unexpected Ollama response (no 'response' key):\n{body}"
        )

    return body["response"]

