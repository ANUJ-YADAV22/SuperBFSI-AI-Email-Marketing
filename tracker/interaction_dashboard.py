"""
tracker/interaction_dashboard.py  –  Stage 5
=============================================
Per-Customer Interaction Dashboard

Shows EACH customer's journey individually:
  • Email sent → opened → clicked → converted
  • Timeline of interactions with timestamps
  • Interaction funnel per customer
  • Customer-level feedback signals that fed into model retraining
  • Auto-triggers feedback loop when new events arrive
"""

import json
import os
import time
from datetime import datetime

import pandas as pd
import streamlit as st

try:
    from streamlit_autorefresh import st_autorefresh
    AUTOREFRESH_OK = True
except ImportError:
    AUTOREFRESH_OK = False

try:
    import plotly.graph_objects as go
    import plotly.express as px
    PLOTLY_OK = True
except ImportError:
    PLOTLY_OK = False

DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "data")


# ── Colour helpers ─────────────────────────────────────────────────────────────

STATUS_COLOR = {
    "converted": "#43a047",
    "clicked":   "#1976d2",
    "opened":    "#fb8c00",
    "sent":      "#9e9e9e",
}

STATUS_ICON = {
    "converted": "✅",
    "clicked":   "🖱️",
    "opened":    "👁️",
    "sent":      "📧",
}

SIGNAL_ICON = {
    "converted":   "✅",
    "clicked":     "🖱️",
    "opened":      "👁️",
    "helpful":     "👍",
    "ignored":     "😶",
    "not_useful":  "👎",
    "unsubscribe": "🚫",
}


# ── Timeline chart for one customer ───────────────────────────────────────────

def _customer_timeline(record: dict):
    """Plotly Gantt-like timeline showing email journey for one customer."""
    events = []
    if record.get("sent_at"):
        events.append(("📧 Sent",      record["sent_at"]))
    if record.get("opened_at"):
        events.append(("👁️ Opened",   record["opened_at"]))
    if record.get("clicked_at"):
        events.append(("🖱️ Clicked",  record["clicked_at"]))
    if record.get("converted_at"):
        events.append(("✅ Converted", record["converted_at"]))

    if not events:
        st.caption("No timeline events yet.")
        return

    if PLOTLY_OK and len(events) > 1:
        labels = [e[0] for e in events]
        times  = [e[1][:19].replace("T", " ") for e in events]
        fig = go.Figure()
        for i, (label, ts) in enumerate(zip(labels, times)):
            fig.add_trace(go.Scatter(
                x=[ts], y=[label],
                mode="markers+text",
                text=[ts.split(" ")[1]],
                textposition="top center",
                marker=dict(size=18, symbol="circle",
                            color=["#9e9e9e","#fb8c00","#1976d2","#43a047"][i]),
                showlegend=False,
            ))
        fig.update_layout(
            height=160, margin=dict(l=0, r=0, t=10, b=0),
            xaxis_title="Time", yaxis_title="",
            paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        )
        st.plotly_chart(fig, use_container_width=True)
    else:
        for label, ts in events:
            st.markdown(f"**{label}** — `{ts[:19].replace('T',' ')}`")


# ── Per-customer card ──────────────────────────────────────────────────────────

def _customer_card(record: dict, feedback_events: list[dict], idx: int):
    """Render one customer's full interaction card."""
    status  = record.get("status", "sent")
    icon    = STATUS_ICON.get(status, "📧")
    color   = STATUS_COLOR.get(status, "#9e9e9e")
    name    = record.get("customer_name", record.get("email", "Unknown"))
    score   = record.get("conversion_score", 0)

    # Score bar colour
    bar_color = "#43a047" if score >= 0.65 else ("#fb8c00" if score >= 0.4 else "#ef5350")

    st.markdown(
        f"""
        <div style="border:1px solid {color}; border-left:5px solid {color};
                    border-radius:8px; padding:14px 18px; margin-bottom:8px;
                    background:rgba(0,0,0,0.02);">
          <div style="display:flex; justify-content:space-between; align-items:center;">
            <span style="font-size:17px; font-weight:600;">{icon} {name}</span>
            <span style="background:{color}; color:#fff; border-radius:20px;
                         padding:3px 12px; font-size:12px; font-weight:600;">
              {status.upper()}
            </span>
          </div>
          <div style="font-size:12px; color:#666; margin:4px 0 8px;">
            📧 {record.get('email','')} &nbsp;|&nbsp;
            📦 {record.get('product','')} &nbsp;|&nbsp;
            🎭 {record.get('tone','')} &nbsp;|&nbsp;
            ⏰ {record.get('send_time','')}
          </div>
          <div style="background:#e0e0e0; border-radius:4px; height:8px; margin:6px 0;">
            <div style="background:{bar_color}; width:{int(score*100)}%;
                        height:8px; border-radius:4px;"></div>
          </div>
          <div style="font-size:11px; color:#888;">
            Conversion Score: <strong>{score:.2f}</strong>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    with st.expander(f"📊 {name} — Full Journey", expanded=False):
        col_l, col_r = st.columns([3, 2])

        with col_l:
            st.markdown("**🕐 Interaction Timeline**")
            _customer_timeline(record)

            st.markdown("**📋 Interaction Events**")
            ev_rows = []
            if record.get("sent_at"):
                ev_rows.append({"Event": "📧 Email Sent",  "Time": record["sent_at"][:19].replace("T"," "), "Source": "System"})
            if record.get("opened"):
                ev_rows.append({"Event": "👁️ Email Opened", "Time": (record.get("opened_at") or "")[:19].replace("T"," "), "Source": "Pixel"})
            if record.get("clicked"):
                ev_rows.append({"Event": "🖱️ CTA Clicked", "Time": (record.get("clicked_at") or "")[:19].replace("T"," "), "Source": "Link"})
            if record.get("converted"):
                ev_rows.append({"Event": "✅ Converted",   "Time": (record.get("converted_at") or "")[:19].replace("T"," "), "Source": "Form"})
            if ev_rows:
                st.dataframe(pd.DataFrame(ev_rows), use_container_width=True, hide_index=True)
            else:
                st.caption("No events yet.")

        with col_r:
            st.markdown("**🤖 ML Prediction Used**")
            st.markdown(f"- **Product:** {record.get('product','—')}")
            st.markdown(f"- **Tone:** {record.get('tone','—')}")
            st.markdown(f"- **Send Time:** {record.get('send_time','—')}")
            st.markdown(f"- **Score:** `{score:.3f}`")
            st.markdown(f"- **Segment:** {record.get('segment','—')}")

            # Feedback signals for this customer
            cust_fb = [f for f in feedback_events if f.get("email") == record.get("email")]
            if cust_fb:
                st.markdown("**📣 Feedback Signals (→ Retraining)**")
                for fb in cust_fb:
                    sig   = fb.get("signal", "")
                    used  = "✅ Used" if fb.get("used_in_training") else "⏳ Pending"
                    st.markdown(
                        f"- {SIGNAL_ICON.get(sig,'•')} `{sig}` — {used} "
                        f"<small style='color:#999'>(score adj → {_target_score(sig):.2f})</small>",
                        unsafe_allow_html=True,
                    )
            else:
                st.caption("No feedback signals yet.")


def _target_score(signal: str) -> float:
    targets = {
        "converted": 0.92, "clicked": 0.72, "opened": 0.58,
        "helpful": 0.65, "ignored": 0.12, "not_useful": 0.18, "unsubscribe": 0.05,
    }
    return targets.get(signal, 0.5)


# ── Summary funnel ─────────────────────────────────────────────────────────────

def _summary_funnel(stats: dict):
    stages = ["Sent", "Opened", "Clicked", "Converted"]
    values = [
        stats["total_sent"], stats["total_opened"],
        stats["total_clicked"], stats["total_converted"],
    ]
    if PLOTLY_OK:
        fig = go.Figure(go.Funnel(
            y=stages, x=values,
            textinfo="value+percent initial",
            marker=dict(color=["#9e9e9e", "#fb8c00", "#1976d2", "#43a047"]),
        ))
        fig.update_layout(
            height=250, margin=dict(l=0, r=0, t=10, b=0),
            paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        )
        st.plotly_chart(fig, use_container_width=True)


def _score_distribution(records: list[dict]):
    if not records or not PLOTLY_OK:
        return
    scores = [r.get("conversion_score", 0) for r in records]
    statuses = [r.get("status", "sent") for r in records]
    fig = px.histogram(
        x=scores, color=statuses,
        nbins=20,
        labels={"x": "Conversion Score", "color": "Status"},
        color_discrete_map=STATUS_COLOR,
        title="Score Distribution by Status",
    )
    fig.update_layout(
        height=220, margin=dict(l=0, r=0, t=30, b=0),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        showlegend=True,
    )
    st.plotly_chart(fig, use_container_width=True)


# ── Auto-retrain trigger ───────────────────────────────────────────────────────

def _maybe_auto_retrain(store, min_events: int = 5):
    """Silently retrain if enough new feedback has accumulated."""
    unused = store.get_unused()
    if len(unused) >= min_events:
        return True, len(unused)
    return False, len(unused)


# ── Main render function ───────────────────────────────────────────────────────

def render_interaction_dashboard():
    """
    Full per-customer interaction dashboard with live feedback loop status.
    """
    from tracker.email_tracker   import get_tracker
    from feedback.feedback_store import get_feedback_store

    # ── Auto-refresh ──────────────────────────────────────────────────────────
    if AUTOREFRESH_OK:
        st_autorefresh(interval=10_000, key="interaction_refresh")

    # ── Header ────────────────────────────────────────────────────────────────
    col_title, col_btn = st.columns([5, 1])
    with col_title:
        st.subheader("👤 Per-Customer Interaction Tracker")
        st.caption("See every customer's email journey in real time — open, click, convert, and feedback signals.")
    with col_btn:
        st.markdown("<div style='margin-top:24px'>", unsafe_allow_html=True)
        if st.button("🔄 Refresh", use_container_width=True, key="int_refresh"):
            st.rerun()
        st.markdown("</div>", unsafe_allow_html=True)

    # ── Load data ─────────────────────────────────────────────────────────────
    tracker = get_tracker()
    tracker.reload()
    stats   = tracker.get_stats()
    records = stats.get("records", [])

    store   = get_feedback_store()
    synced  = store.sync_from_tracker(records)
    store.reload()
    fb_stats = store.get_stats()
    fb_records = fb_stats.get("records", [])

    if synced:
        st.toast(f"🔄 {synced} new interaction(s) synced to feedback store", icon="🔄")

    if not records:
        st.info("📭 No emails tracked yet. Run a **🧠 Personalised Campaign** first, then check back here.")
        return

    # ── KPI Row ───────────────────────────────────────────────────────────────
    st.markdown("---")
    k1, k2, k3, k4, k5 = st.columns(5)
    k1.metric("📧 Sent",       stats["total_sent"])
    k2.metric("👁️ Opened",    stats["total_opened"],    f"{stats['open_rate']}%")
    k3.metric("🖱️ Clicked",   stats["total_clicked"],   f"{stats['click_rate']}%")
    k4.metric("✅ Converted",  stats["total_converted"], f"{stats['conversion_rate']}%")
    k5.metric("📣 Feedback",   fb_stats.get("total", 0))

    # ── Charts row ────────────────────────────────────────────────────────────
    st.markdown("---")
    col_f, col_s = st.columns(2)
    with col_f:
        st.markdown("**Conversion Funnel**")
        _summary_funnel(stats)
    with col_s:
        st.markdown("**Score Distribution**")
        _score_distribution(records)

    # ── Feedback Loop Status ──────────────────────────────────────────────────
    st.markdown("---")
    st.subheader("🔁 Feedback Loop Status")

    can_retrain, unused_count = _maybe_auto_retrain(store, min_events=5)
    fb_col1, fb_col2, fb_col3 = st.columns(3)
    fb_col1.metric("📊 Total Signals",   fb_stats.get("total",    0))
    fb_col2.metric("✅ Positive",         fb_stats.get("positive", 0))
    fb_col3.metric("⏳ Unused (pending)", unused_count,
                   help="Signals not yet used in retraining")

    if can_retrain:
        st.warning(
            f"🤖 **{unused_count} new signals** accumulated — model is ready to retrain! "
            "Click below or go to **🔄 Feedback Loop** tab.",
            icon="🚨",
        )
        if st.button("⚡ Auto-Retrain Now", type="primary"):
            from feedback.feedback_trainer import run_feedback_loop
            with st.spinner("Retraining model on new interactions…"):
                result = run_feedback_loop(min_events=unused_count)
            if result["status"] == "success":
                st.success(
                    f"✅ Model retrained! Used **{result['feedback_used']}** signals, "
                    f"added **{result['new_rows_added']}** training rows. "
                    f"Total dataset: **{result['total_training_rows']:,}** rows."
                )
                st.json(result["accuracy"])
                st.rerun()
            else:
                st.warning(result.get("reason", "Retrain skipped."))
    else:
        needed = max(0, 5 - unused_count)
        st.info(
            f"📈 {unused_count} unused signals collected. Need **{needed} more** to trigger retraining. "
            "Keep sending campaigns!",
            icon="ℹ️",
        )

    # ── Filter + Sort controls ────────────────────────────────────────────────
    st.markdown("---")
    st.subheader("👤 Customer Interactions")

    ctrl1, ctrl2, ctrl3 = st.columns(3)
    with ctrl1:
        filter_status = st.selectbox(
            "Filter by Status",
            ["All", "converted", "clicked", "opened", "sent"],
            key="int_filter_status",
        )
    with ctrl2:
        sort_by = st.selectbox(
            "Sort by",
            ["Conversion Score ↓", "Most Recent Activity", "Name A→Z"],
            key="int_sort",
        )
    with ctrl3:
        search_q = st.text_input("🔍 Search customer name / email", key="int_search")

    # Apply filter
    filtered = records
    if filter_status != "All":
        filtered = [r for r in filtered if r.get("status") == filter_status]
    if search_q:
        q = search_q.lower()
        filtered = [r for r in filtered
                    if q in r.get("customer_name", "").lower()
                    or q in r.get("email", "").lower()]

    # Apply sort
    if sort_by == "Conversion Score ↓":
        filtered = sorted(filtered, key=lambda x: x.get("conversion_score", 0), reverse=True)
    elif sort_by == "Most Recent Activity":
        def _latest_ts(r):
            for key in ["converted_at", "clicked_at", "opened_at", "sent_at"]:
                if r.get(key):
                    return r[key]
            return ""
        filtered = sorted(filtered, key=_latest_ts, reverse=True)
    else:
        filtered = sorted(filtered, key=lambda x: x.get("customer_name", ""))

    st.caption(f"Showing **{len(filtered)}** of **{len(records)}** customers")

    # ── Customer Cards ────────────────────────────────────────────────────────
    for i, record in enumerate(filtered):
        _customer_card(record, fb_records, i)

    # ── Bulk interaction table ─────────────────────────────────────────────────
    st.markdown("---")
    with st.expander("📊 Bulk Interaction Table (all customers)"):
        rows = []
        for r in records:
            rows.append({
                "Customer":    r.get("customer_name", ""),
                "Email":       r.get("email", ""),
                "Product":     r.get("product", ""),
                "Tone":        r.get("tone", ""),
                "Score":       r.get("conversion_score", 0),
                "📧 Sent":    "✅" if r.get("sent_at")    else "—",
                "👁️ Opened":  "✅" if r.get("opened")     else "—",
                "🖱️ Clicked": "✅" if r.get("clicked")    else "—",
                "✅ Converted":"✅" if r.get("converted")  else "—",
                "Status":      (STATUS_ICON.get(r.get("status","sent"),"📧") + " " + r.get("status","sent")).title(),
                "Feedback":    str(len([f for f in fb_records if f.get("email") == r.get("email")])) + " signals",
            })
        if rows:
            df = pd.DataFrame(rows)
            st.dataframe(
                df.style.background_gradient(subset=["Score"], cmap="RdYlGn"),
                use_container_width=True,
                hide_index=True,
            )
            st.download_button(
                "⬇️ Download Interaction Report",
                data=df.to_csv(index=False),
                file_name="customer_interactions.csv",
                mime="text/csv",
            )

    # ── Feedback signals table ────────────────────────────────────────────────
    st.markdown("---")
    with st.expander("📣 All Feedback Signals (what the model will learn from)"):
        if fb_records:
            fb_rows = []
            for fb in fb_records:
                fb_rows.append({
                    "Customer":  fb.get("customer_name", ""),
                    "Signal":    SIGNAL_ICON.get(fb.get("signal",""), "") + " " + fb.get("signal", ""),
                    "Source":    fb.get("source", ""),
                    "Product":   fb.get("predicted_product", ""),
                    "Tone":      fb.get("predicted_tone", ""),
                    "Score":     fb.get("conversion_score", 0),
                    "→ Adjusted": _target_score(fb.get("signal", "")),
                    "Used?":     "✅ Yes" if fb.get("used_in_training") else "⏳ Pending",
                    "Recorded":  (fb.get("recorded_at") or "")[:16].replace("T", " "),
                })
            st.dataframe(pd.DataFrame(fb_rows), use_container_width=True, hide_index=True)
        else:
            st.info("No feedback signals yet.")
