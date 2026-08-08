"""
evaluation/eval_dashboard.py
==============================
Streamlit page: LLM Eval & Observability Dashboard

Shows:
  • Rubric score trend over generated emails (is quality drifting?)
  • Per-rule pass rate (exactly which writing-contract rule breaks most)
  • Per-stage latency (personalisation / segment_email / qa / llm_judge)
  • A "run golden set now" button — regenerates emails for a fixed set of
    customer profiles and shows the resulting scores immediately, so a
    prompt change can be sanity-checked interactively, not just in CI.
"""

import json
import os

import pandas as pd
import streamlit as st

from evaluation.eval_store import load_scores, load_traces, score_summary, trace_summary

DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "data")
GOLDEN_SET_PATH = os.path.join(DATA_DIR, "golden_customers.json")


def render_eval_dashboard():
    st.subheader("🧪 LLM Eval & Observability")
    st.caption(
        "Every generated email is scored against the writing contract "
        "`agents/personalisation_agent.py` asks the LLM to follow — and every "
        "LLM call is timed. This is how you'd catch a prompt or model change "
        "quietly making output worse, instead of finding out from a customer."
    )

    scores = load_scores()
    traces = load_traces()

    if not scores and not traces:
        st.info(
            "No eval data yet — generate at least one personalised email "
            "(Stage 3 → Personalised Campaign) and it'll show up here."
        )
        _render_golden_set_runner()
        return

    # ── Top-line metrics ──────────────────────────────────────────────────────
    summ = score_summary()
    col1, col2, col3 = st.columns(3)
    col1.metric("Emails Scored", summ["count"])
    col2.metric("Avg. Rubric Score", f"{summ['avg_score'] * 100:.0f}%")
    worst_rule = min(summ["rule_pass_rates"].items(), key=lambda kv: kv[1]) if summ["rule_pass_rates"] else None
    col3.metric("Weakest Rule", worst_rule[0] if worst_rule else "—",
                f"{worst_rule[1] * 100:.0f}% pass" if worst_rule else "")

    # ── Score trend ───────────────────────────────────────────────────────────
    if scores:
        st.markdown("**Rubric score over time**")
        df_scores = pd.DataFrame(scores)
        df_scores["timestamp"] = pd.to_datetime(df_scores["timestamp"])
        st.line_chart(df_scores.set_index("timestamp")["score"])

        st.markdown("**Pass rate per writing-contract rule**")
        rule_df = pd.DataFrame(
            [{"rule": k, "pass_rate": v} for k, v in summ["rule_pass_rates"].items()]
        ).sort_values("pass_rate")
        st.bar_chart(rule_df.set_index("rule")["pass_rate"])

        with st.expander("Recent scored emails"):
            recent = pd.DataFrame(scores[-15:])[["timestamp", "customer", "product", "score", "word_count"]]
            st.dataframe(recent.iloc[::-1], use_container_width=True, hide_index=True)

    # ── Latency / observability ──────────────────────────────────────────────
    if traces:
        st.markdown("---")
        st.markdown("**Latency by pipeline stage**")
        tsumm = trace_summary()
        lat_df = pd.DataFrame([
            {"stage": stage, "calls": s["count"], "avg_latency_ms": s["avg_latency_ms"],
             "p95_latency_ms": s["p95_latency_ms"], "est_tokens": s["total_tokens_est"]}
            for stage, s in tsumm.items()
        ])
        st.dataframe(lat_df, use_container_width=True, hide_index=True)
        st.bar_chart(lat_df.set_index("stage")["avg_latency_ms"])

    st.markdown("---")
    _render_golden_set_runner()


def _render_golden_set_runner():
    st.markdown("**Golden set — regression check**")
    st.caption(
        "5 fixed, diverse customer profiles (data/golden_customers.json). "
        "Regenerate emails for all of them and see the rubric scores "
        "immediately — the same check `tests/test_eval_harness.py` runs in CI."
    )
    if st.button("▶ Run golden set now"):
        from agents.personalisation_agent import generate_personalised_email
        from models.behaviour_predictor import BehaviourPredictor

        with open(GOLDEN_SET_PATH) as f:
            golden_customers = json.load(f)

        predictor = BehaviourPredictor()
        rows = []
        progress = st.progress(0)
        for i, customer in enumerate(golden_customers):
            try:
                prediction = predictor.predict(customer)
            except Exception:
                prediction = {"best_product": customer.get("product_interest", "Personal Loan"),
                              "best_tone": "Professional", "best_time": "Morning",
                              "conversion_score": 0.5}
            generated = generate_personalised_email(customer, prediction)
            scores = load_scores()
            last = scores[-1] if scores else {"score": None}
            rows.append({"customer": customer["name"], "product": generated["product"],
                         "tone": generated["tone"], "score": last["score"]})
            progress.progress((i + 1) / len(golden_customers))

        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
        avg = sum(r["score"] for r in rows if r["score"] is not None) / len(rows)
        if avg >= 0.8:
            st.success(f"Golden set average score: {avg * 100:.0f}% — healthy.")
        else:
            st.warning(f"Golden set average score: {avg * 100:.0f}% — below the 80% bar, worth a look.")
