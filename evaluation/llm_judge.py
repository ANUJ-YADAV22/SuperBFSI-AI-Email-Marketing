"""
evaluation/llm_judge.py
=========================
The rubric in evaluation/rubric.py catches mechanical contract violations
(word count, banned words, missing CTA) but can't judge things like "does
this actually sound Urgent vs. Professional?" or "is this personalization
generic filler or does it actually use the customer's situation?" — that
needs a semantic read, which needs a second model call.

This is a classic LLM-as-judge pattern: a separate, constrained prompt asks
the model to score the email it (or another model) already wrote, on a
fixed rubric, and return structured JSON. It's deliberately skipped in
DEMO_MODE — an LLM-as-judge over a canned demo string is theater, not
evaluation — so this only runs against real generations, as a second signal
alongside the free, deterministic rubric checks.
"""

from __future__ import annotations

import json
import re

from utils.llm import DEMO_MODE, query_ollama

JUDGE_DIMENSIONS = ["tone_match", "personalization_depth", "persuasiveness"]

_JUDGE_PROMPT = """You are a strict BFSI marketing quality reviewer. Score the
email below on three dimensions, each from 1 (poor) to 5 (excellent).

TARGET TONE: {tone}
CUSTOMER CONTEXT: {context}

EMAIL SUBJECT: {subject}
EMAIL BODY:
{body}

Score:
- tone_match: does the writing genuinely match the target tone "{tone}",
  not just claim to?
- personalization_depth: does it use specific facts about this customer
  (not generic filler that could apply to anyone)?
- persuasiveness: is the case for acting now actually convincing?

Respond with ONLY a JSON object, no other text, in exactly this shape:
{{"tone_match": <1-5>, "personalization_depth": <1-5>, "persuasiveness": <1-5>, "reason": "<one short sentence>"}}
"""


def judge_email(customer: dict, generated: dict) -> dict | None:
    """
    Ask the LLM to grade its own (or another agent's) email output.
    Returns None in DEMO_MODE or if the judge call/parse fails — callers
    should treat a None judge score as "unavailable", not "zero".
    """
    if DEMO_MODE:
        return None

    context = (
        f"{customer.get('name', 'the customer')}, {customer.get('age', '?')}, "
        f"{customer.get('location', '?')}, income ₹{customer.get('income', '?')}"
    )
    prompt = _JUDGE_PROMPT.format(
        tone=generated.get("tone", "Professional"),
        context=context,
        subject=generated.get("subject", ""),
        body=generated.get("body", ""),
    )

    try:
        raw = query_ollama(prompt, stage="llm_judge")
        match = re.search(r"\{.*\}", raw, flags=re.DOTALL)
        if not match:
            return None
        parsed = json.loads(match.group(0))
    except Exception:
        return None

    if not all(d in parsed for d in JUDGE_DIMENSIONS):
        return None

    scores = {d: float(parsed[d]) for d in JUDGE_DIMENSIONS}
    scores["overall"] = round(sum(scores.values()) / len(scores), 2)
    scores["reason"] = parsed.get("reason", "")
    return scores
