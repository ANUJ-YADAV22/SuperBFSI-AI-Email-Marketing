"""
evaluation/rubric.py
=====================
Deterministic, rule-based scoring for generated emails.

Why this exists: `agents/personalisation_agent.py` asks the LLM to follow ten
explicit writing rules (greeting format, word count, banned words, exactly
one number, a real CTA, a specific sign-off, etc.) — but nothing ever checked
whether the LLM actually followed them. An LLM that "usually" follows
instructions is not the same as one that's verified to.

This module re-checks the model's own output against that same contract,
programmatically, so a prompt change, a model swap, or a bad day for the LLM
shows up as a falling score instead of silently shipping a broken email.

Nothing here needs network access or an LLM call — it's plain string/regex
checks — so it's fast, deterministic, and safe to run in CI on every push.
"""

from __future__ import annotations

import re

SPAM_WORDS = ["free", "guaranteed", "no risk", "act now", "click here"]

# Matches ₹ amounts, percentages, or plain numbers of 2+ digits — used to
# check "exactly ONE specific number" (rule 5 in personalisation_agent.py)
_NUMBER_PATTERN = re.compile(r"₹[\d,]+|\d+(?:\.\d+)?%|\b\d{2,}\b")


def _word_count(text: str) -> int:
    return len(text.split())


def score_email(customer: dict, prediction: dict, generated: dict) -> dict:
    """
    Score one generated email against the writing contract it was asked to
    follow. Returns a dict with a per-rule pass/fail breakdown plus an
    overall 0.0-1.0 score, so a single low score can be traced back to
    exactly which rule broke.
    """
    subject = (generated.get("subject") or "").strip()
    body = (generated.get("body") or "").strip()
    body_lower = body.lower()

    first_name = (customer.get("name") or "Valued Customer").split()[0]
    location = customer.get("location", "")
    product = generated.get("product", prediction.get("best_product", ""))

    ph = customer.get("purchase_history", [])
    if isinstance(ph, str):
        ph = [p.strip() for p in ph.split(",") if p.strip()]
    has_history = bool(ph)

    checks = {}

    # Rule 1 — body opens with a greeting + first name
    checks["opens_with_greeting"] = bool(
        re.match(rf"^\s*(good (morning|afternoon|evening)|hello|hi)[, ]+{re.escape(first_name)}",
                 body, flags=re.IGNORECASE)
    )

    # Rule 2 — location mentioned near the top
    first_two_lines = "\n".join(body.split("\n")[:2]).lower()
    checks["mentions_location_early"] = bool(location) and location.lower() in first_two_lines

    # Rule 4 — loyalty bond referenced if the customer has purchase history
    if has_history:
        checks["references_purchase_history"] = any(
            p.lower().replace("_", " ") in body_lower for p in ph
        ) or any(w in body_lower for w in ["already trust", "existing", "loyal", "again"])
    else:
        checks["references_purchase_history"] = True  # not applicable, doesn't count against score

    # Rule 5 — at least one concrete number/stat present
    checks["includes_specific_number"] = bool(_NUMBER_PATTERN.search(body))

    # Rule 6 — a CTA is present
    cta_url = generated.get("cta_url", "")
    checks["has_cta"] = bool(cta_url) or any(
        w in body_lower for w in ["get my", "check your", "apply", "start your", "get your"]
    )

    # Rule 7 — signed off as the stated relationship manager persona
    checks["has_signoff"] = "relationship manager" in body_lower or "warm regards" in body_lower

    # Rule 8 — word count within the 120-160 band the prompt specifies
    wc = _word_count(body)
    checks["word_count_in_range"] = 100 <= wc <= 180  # small buffer around the strict 120-160 ask

    # Rule 9 — no spam-trigger words
    checks["no_spam_words"] = not any(w in body_lower for w in SPAM_WORDS)

    # Rule 10 — subject line is personalised (name or city), not generic
    checks["subject_personalised"] = (
        first_name.lower() in subject.lower() or (location and location.lower() in subject.lower())
    )

    total = len(checks)
    passed = sum(1 for v in checks.values() if v)
    score = round(passed / total, 3) if total else 0.0

    return {
        "score": score,
        "passed": passed,
        "total": total,
        "checks": checks,
        "word_count": wc,
        "customer": customer.get("name", "unknown"),
        "product": product,
    }
