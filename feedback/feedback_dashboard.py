"""
feedback/feedback_dashboard.py
================================
Streamlit page: Feedback Loop Dashboard

Shows:
  • All feedback signals collected (opened / clicked / helpful / not_useful etc.)
  • Model retraining history (when, how many events, accuracy before/after)
  • Button to manually trigger retraining
  • Auto-retrain toggle (retrain automatically when threshold reached)
"""

import json
import os
import pandas as pd
import streamlit as st

try:
    from streamlit_autorefresh import st_autorefresh
    AUTOREFRESH_OK = True
except ImportError:
    AUTOREFRESH_OK = False

DATA_DIR    = os.path.join(os.path.dirname(__file__), "..", "data")
RETRAIN_LOG = os.path.join(DATA_DIR, "retrain_history.json")


def render_feedback_dashboard():
    from feedback.feedback_store   import get_feedback_store
    from feedback.feedback_trainer import run_feedback_loop, FeedbackTrainer
    from tracker.email_tracker     import get_tracker

    store   = get_feedback_store()
    trainer = FeedbackTrainer()
    tracker = get_tracker()

    # ── Header ─────────────────────────────────────────────────────────────────
    st.subheader("🔄 Feedback Loop — Model Retraining")
    st.caption(
        "Every time a customer opens, clicks, rates, or ignores an email, "
        "that behaviour is recorded as a feedback signal. "
        "When enough signals accumulate, the ML model retrains itself to predict better next time."
    )
    st.markdown("---")

    # ── How it works explainer ─────────────────────────────────────────────────
    with st.expander("ℹ️ How the feedback loop works"):
        st.markdown("""
**Step 1 — Campaign sent**
Every email contains:
- An invisible tracking pixel (open tracking)
- A tracked CTA button (click tracking)
- 👍 / 👎 / 🚫 feedback buttons in the footer (explicit feedback)

**Step 2 — Signals collected**

| Signal | Source | Meaning | Score Impact |
|---|---|---|---|
| `converted` | Automatic | Filled the product form | ↑ boosted to 0.92 |
| `clicked` | Automatic | Clicked the CTA button | ↑ boosted to 0.72 |
| `opened` | Automatic | Opened the email | ↑ boosted to 0.58 |
| `helpful` | Customer click | Clicked 👍 | ↑ boosted to 0.65 |
| `ignored` | Automatic (48h) | Never opened | ↓ pushed to 0.12 |
| `not_useful` | Customer click | Clicked 👎 | ↓ pushed to 0.18 |
| `unsubscribe` | Customer click | Clicked 🚫 | ↓ pushed to 0.05 |

**Step 3 — Retraining**

Each signal becomes a new training row with an adjusted conversion_score.
The model retrains on the combined original data + all feedback rows.
The more campaigns you run → the smarter the model gets.
        """)

    # ── Auto-sync tracker → feedback store on every page load ────────────────
    tracker.reload()
    synced = store.sync_from_tracker(tracker._data)
    store.reload()   # reload after sync so stats are fresh

    # ── Feedback stats ─────────────────────────────────────────────────────────
    stats = store.get_stats()

    if synced:
        st.toast(f"🔄 {synced} new events synced from tracker", icon="🔄")

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("📊 Total Signals",   stats["total"])
    col2.metric("✅ Positive",         stats["positive"])
    col3.metric("❌ Negative",         stats["negative"])
    col4.metric("🆕 Unused (new)",     stats["unused"],
                help="Feedback events not yet used in retraining")

    st.markdown("---")

    # ── Signal breakdown ───────────────────────────────────────────────────────
    if stats["by_signal"]:
        st.subheader("📊 Feedback Signal Breakdown")

        signal_icons = {
            "converted":   "✅ Converted",
            "clicked":     "🖱️ Clicked",
            "opened":      "👁️ Opened",
            "helpful":     "👍 Helpful",
            "ignored":     "😶 Ignored",
            "not_useful":  "👎 Not Useful",
            "unsubscribe": "🚫 Unsubscribed",
        }

        sig_rows = [
            {
                "Signal":  signal_icons.get(k, k),
                "Count":   v,
                "Impact":  "Positive" if k in {"converted","clicked","opened","helpful"} else "Negative",
            }
            for k, v in stats["by_signal"].items()
        ]
        st.dataframe(
            pd.DataFrame(sig_rows),
            use_container_width=True,
            hide_index=True,
        )

    st.markdown("---")

    # ── Retrain controls ───────────────────────────────────────────────────────
    st.subheader("🤖 Retrain the Model")

    min_events = st.slider(
        "Minimum new feedback events before retraining",
        min_value=2, max_value=50, value=5,
        help="Model only retrains when this many new unused signals exist"
    )

    col_a, col_b = st.columns(2)

    with col_a:
        if st.button("🔄 Run Feedback Loop Now", use_container_width=True):
            with st.spinner("Syncing feedback and retraining model…"):
                result = run_feedback_loop(min_events=min_events)

            if result["status"] == "success":
                st.success(
                    f"✅ Model retrained successfully!\n\n"
                    f"- Feedback events used: **{result['feedback_used']}**\n"
                    f"- New training rows added: **{result['new_rows_added']}**\n"
                    f"- Total training rows: **{result['total_training_rows']:,}**"
                )
                st.json(result["accuracy"])
            else:
                st.warning(f"⚠️ {result['reason']}")
                st.info(
                    f"Currently {result.get('unused', 0)} unused feedback events. "
                    f"Need {min_events} to trigger retraining. "
                    "Run more campaigns or lower the threshold."
                )

    with col_b:
        if st.button("🗑️ Clear All Feedback Data", use_container_width=True):
            if st.session_state.get("confirm_clear_feedback"):
                store.clear()
                st.success("Feedback data cleared.")
                st.session_state.confirm_clear_feedback = False
                st.rerun()
            else:
                st.session_state.confirm_clear_feedback = True
                st.warning("Click again to confirm.")

    st.markdown("---")

    # ── Retrain history ────────────────────────────────────────────────────────
    st.subheader("📜 Retraining History")

    history = trainer.get_history()

    if not history:
        st.info("No retraining runs yet. Click 'Run Feedback Loop Now' to start.")
    else:
        history_rows = []
        for h in reversed(history):
            acc = h.get("accuracy", {})
            history_rows.append({
                "Retrained At":      h["retrained_at"][:16].replace("T", " "),
                "Feedback Events":   h["feedback_events"],
                "Training Rows":     f"{h['total_training_rows']:,}",
                "Product Acc.":      f"{acc.get('best_product', '—')}",
                "Tone Acc.":         f"{acc.get('best_tone', '—')}",
                "Time Acc.":         f"{acc.get('best_time_to_send', '—')}",
                "Signals":           ", ".join(f"{k}:{v}" for k, v in h.get("signals", {}).items()),
            })
        st.dataframe(
            pd.DataFrame(history_rows),
            use_container_width=True,
            hide_index=True,
        )

    st.markdown("---")

    # ── Raw feedback log ───────────────────────────────────────────────────────
    with st.expander("📄 Raw Feedback Log"):
        records = stats.get("records", [])
        if records:
            df = pd.DataFrame(records)
            show = [c for c in [
                "customer_name", "email", "signal", "source",
                "predicted_product", "predicted_tone", "predicted_time",
                "conversion_score", "used_in_training", "recorded_at"
            ] if c in df.columns]
            st.dataframe(df[show], use_container_width=True, hide_index=True)
            st.download_button(
                "⬇️ Download Feedback Log",
                data=df.to_json(orient="records", indent=2),
                file_name="feedback_log.json",
                mime="application/json",
            )
        else:
            st.info("No feedback events yet.")

    # ── Auto-refresh ───────────────────────────────────────────────────────────
    if AUTOREFRESH_OK:
        st_autorefresh(interval=15_000, key="fb_autorefresh")
    else:
        st.caption("⏱️ Install streamlit-autorefresh for live updates.")
