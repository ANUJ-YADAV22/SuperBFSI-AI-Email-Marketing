"""
tracker/conversion_dashboard.py  –  FIXED
==========================================
Now reads live data from the tracking server API instead of
simulating engagement. Falls back to file if server is down.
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

try:
    import plotly.graph_objects as go
    PLOTLY_OK = True
except ImportError:
    PLOTLY_OK = False

import requests
from dotenv import dotenv_values

DATA_DIR     = os.path.join(os.path.dirname(__file__), "..", "data")
TRACKER_FILE = os.path.join(DATA_DIR, "email_tracker.json")


def _get_server_url():
    cfg = dotenv_values(os.path.join(os.path.dirname(__file__), "..", ".env"))
    return cfg.get("TRACKING_SERVER_URL", "http://localhost:5001").rstrip("/")


def _fetch_stats():
    """Try live server first, fall back to local file."""
    url = _get_server_url()
    try:
        r = requests.get(f"{url}/api/stats", timeout=3)
        if r.ok:
            return r.json(), True
    except Exception:
        pass

    # Fallback: read from file
    if os.path.exists(TRACKER_FILE):
        with open(TRACKER_FILE) as f:
            data = json.load(f)
        total   = len(data)
        opened  = sum(1 for r in data if r.get("opened"))
        clicked = sum(1 for r in data if r.get("clicked"))
        conv    = sum(1 for r in data if r.get("converted"))
        return {
            "total_sent": total, "total_opened": opened,
            "total_clicked": clicked, "total_converted": conv,
            "open_rate":   round(opened/total*100, 1) if total else 0,
            "click_rate":  round(clicked/total*100, 1) if total else 0,
            "conversion_rate": round(conv/total*100, 1) if total else 0,
            "records": data,
        }, False
    return None, False


def _fetch_queue():
    url = _get_server_url()
    try:
        r = requests.get(f"{url}/api/queue", timeout=3)
        if r.ok:
            return r.json()
    except Exception:
        pass
    queue_file = os.path.join(DATA_DIR, "email_queue.json")
    if os.path.exists(queue_file):
        with open(queue_file) as f:
            items = json.load(f)
        return {
            "total":  len(items),
            "queued": sum(1 for i in items if i.get("status") == "queued"),
            "sent":   sum(1 for i in items if i.get("status") == "sent"),
            "failed": sum(1 for i in items if i.get("status") == "failed"),
            "items":  items,
        }
    return None


def _funnel_chart(stats):
    stages = ["Sent", "Opened", "Clicked", "Converted"]
    values = [stats["total_sent"], stats["total_opened"],
              stats["total_clicked"], stats["total_converted"]]
    if PLOTLY_OK:
        fig = go.Figure(go.Funnel(
            y=stages, x=values,
            textinfo="value+percent initial",
            marker=dict(color=["#1565c0","#1976d2","#42a5f5","#43a047"]),
        ))
        fig.update_layout(
            margin=dict(l=0,r=0,t=10,b=0), height=260,
            paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        )
        st.plotly_chart(fig, use_container_width=True)
    else:
        df = pd.DataFrame({"Stage": stages, "Count": values})
        st.bar_chart(df.set_index("Stage"))


def render_dashboard(tracker=None):
    """Render the live conversion dashboard."""
    if AUTOREFRESH_OK:
        st_autorefresh(interval=10_000, key="dash_refresh")

    server_url = _get_server_url()

    # ── Live dashboard link ───────────────────────────────────────────────────
    st.info(
        f"🌐 **Real-Time Dashboard** → [{server_url}/dashboard]({server_url}/dashboard)  "
        f"(opens in browser, shows instant push notifications when customers open/click)"
    )

    # ── Server status ─────────────────────────────────────────────────────────
    try:
        r = requests.get(f"{server_url}/health", timeout=2)
        if r.ok:
            st.success("✅ Tracking server is running — data is live")
        else:
            st.warning("⚠️ Tracking server returned an error")
    except Exception:
        st.warning(
            "⚠️ Tracking server not running. Start it with: `python server.py`\n\n"
            "Showing last saved data from file instead."
        )

    stats, is_live = _fetch_stats()

    if not stats or stats.get("total_sent", 0) == 0:
        st.info("No emails sent yet. Run a campaign first.")
        return

    # ── KPI row ───────────────────────────────────────────────────────────────
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("📧 Sent",      stats["total_sent"])
    col2.metric("👁️ Opened",   stats["total_opened"],   f"{stats['open_rate']}%")
    col3.metric("🖱️ Clicked",  stats["total_clicked"],  f"{stats['click_rate']}%")
    col4.metric("✅ Converted", stats["total_converted"], f"{stats['conversion_rate']}%")

    # ── Funnel ────────────────────────────────────────────────────────────────
    st.subheader("📊 Conversion Funnel")
    _funnel_chart(stats)

    # ── Records table ─────────────────────────────────────────────────────────
    st.subheader("📋 All Customer Records")
    records = stats.get("records", [])
    if records:
        df = pd.DataFrame([{
            "Customer":    r.get("customer_name", "—"),
            "Email":       r.get("email", ""),
            "Product":     r.get("product", ""),
            "Score":       r.get("conversion_score", 0),
            "Status":      r.get("status", ""),
            "Opened":      "✅" if r.get("opened")    else "—",
            "Clicked":     "✅" if r.get("clicked")   else "—",
            "Converted":   "✅" if r.get("converted") else "—",
            "Opened At":   (r.get("opened_at")    or "")[:19].replace("T"," "),
            "Clicked At":  (r.get("clicked_at")   or "")[:19].replace("T"," "),
        } for r in records])
        st.dataframe(df, use_container_width=True, hide_index=True)


def render_queue_status():
    """Render email queue status."""
    if AUTOREFRESH_OK:
        st_autorefresh(interval=10_000, key="queue_refresh")

    server_url = _get_server_url()
    st.info(
        f"🌐 **Live Dashboard** → [{server_url}/dashboard]({server_url}/dashboard)"
    )

    queue_data = _fetch_queue()
    if not queue_data:
        st.info("No emails in queue. Run a Personalised Campaign first.")
        return

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("📋 Total",    queue_data.get("total",  0))
    c2.metric("⏳ Queued",   queue_data.get("queued", 0))
    c3.metric("✅ Sent",     queue_data.get("sent",   0))
    c4.metric("❌ Failed",   queue_data.get("failed", 0))

    # Unstick + Send Now buttons
    if queue_data.get("queued", 0) > 0:
        col_a, col_b = st.columns([1, 2])
        with col_a:
            if st.button("🔄 Unstick Stuck Emails"):
                try:
                    r = requests.post(f"{server_url}/api/queue/reschedule", json={}, timeout=10)
                    if r.ok:
                        fixed = r.json().get("fixed", 0)
                        st.success(f"✅ Rescheduled {fixed} stale emails — sending in ~10s")
                    else:
                        st.error(f"Server error: {r.text}")
                except Exception as e:
                    st.error(f"Could not reach server: {e}\n\nMake sure `python server.py` is running.")
        with col_b:
            if st.button("▶ Send Queued Emails NOW (skip schedule)"):
                try:
                    r = requests.post(f"{server_url}/api/queue/send-now",
                                      json={}, timeout=60)
                    if r.ok:
                        result = r.json()
                        st.success(f"✅ Sent {result.get('sent',0)} emails!")
                    else:
                        st.error(f"Server error: {r.text}")
                except Exception as e:
                    st.error(
                        f"Could not reach server: {e}\n\n"
                        "Make sure `python server.py` is running."
                    )

    items = queue_data.get("items", [])
    if items:
        st.subheader("📋 Queue Details")
        df = pd.DataFrame([{
            "Customer":     i.get("customer_name", ""),
            "Email":        i.get("email", ""),
            "Product":      i.get("product", ""),
            "Best Time":    i.get("best_time", ""),
            "Score":        i.get("conversion_score", 0),
            "Status":       i.get("status", ""),
            "Scheduled At": (i.get("scheduled_at") or "")[:19].replace("T"," "),
            "Sent At":      (i.get("sent_at")      or "")[:19].replace("T"," "),
            "Error":        i.get("error") or "",
        } for i in items])
        st.dataframe(df, use_container_width=True, hide_index=True)
