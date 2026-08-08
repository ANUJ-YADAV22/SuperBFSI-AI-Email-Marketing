"""
server.py  –  SuperBFSI Unified Real-Time Backend  (FIXED + REALTIME)
=======================================================================
Fixes applied:
  1. Scheduler checks every 10s instead of 30s
  2. On startup: stale queued emails (past their scheduled_at) are
     immediately re-scheduled to fire in 10s — nothing stays stuck
  3. SSE /stream broadcasts FULL records list on every event so the
     dashboard table refreshes instantly without polling
  4. /api/queue/send-now also broadcasts SSE after each send
  5. Added /api/queue/reschedule to unstick queued emails from UI
  6. tracker records include 'subject' field for richer dashboard
  7. CORS headers added so Streamlit dashboard can poll from any port
  8. _process_due_emails is thread-safe with a lock

HOW TO RUN:
  Terminal 1:  python server.py
  Terminal 2:  streamlit run app.py

Then set in .env:
  TRACKING_SERVER_URL=http://localhost:5001
  SCHEDULE_IMMEDIATELY=true   ← sends ~10s after queuing (great for demo)
"""

import json
import os
import queue
import smtplib
import sys
import threading
import time
import uuid
from collections import defaultdict
from datetime import datetime, timedelta
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from urllib.parse import unquote

from dotenv import load_dotenv
from flask import Flask, Response, jsonify, redirect, render_template_string, request

load_dotenv()

# ── Config ─────────────────────────────────────────────────────────────────────
BASE_DIR      = os.path.dirname(__file__)
DATA_DIR      = os.path.join(BASE_DIR, "data")
TRACKER_FILE  = os.path.join(DATA_DIR, "email_tracker.json")
QUEUE_FILE    = os.path.join(DATA_DIR, "email_queue.json")
SENDER_EMAIL  = os.getenv("EMAIL_ADDRESS", "").strip()
APP_PASSWORD  = os.getenv("EMAIL_PASSWORD", "").replace(" ", "").strip()
TRACKING_URL  = os.getenv("TRACKING_SERVER_URL", "http://localhost:5001").rstrip("/")
PORT          = int(os.getenv("TRACKING_PORT", 5001))
SCHEDULE_NOW  = os.getenv("SCHEDULE_IMMEDIATELY", "true").lower() == "true"
DEMO_MODE     = os.getenv("DEMO_MODE", "false").strip().lower() == "true"

os.makedirs(DATA_DIR, exist_ok=True)

app = Flask(__name__)

# ── SSE broadcast queue ────────────────────────────────────────────────────────
_sse_clients: list[queue.Queue] = []
_sse_lock    = threading.Lock()
_file_lock   = threading.Lock()
_send_lock   = threading.Lock()   # prevent concurrent scheduler runs


def _broadcast(event_type: str, data: dict):
    """Push an SSE event to all connected browser clients instantly."""
    payload = json.dumps({
        "type": event_type,
        "data": data,
        "ts":   datetime.now().isoformat(),
    })
    with _sse_lock:
        dead = []
        for q in _sse_clients:
            try:
                q.put_nowait(payload)
            except Exception:
                dead.append(q)
        for q in dead:
            _sse_clients.remove(q)


# ══════════════════════════════════════════════════════════════════════════════
# FILE HELPERS
# ══════════════════════════════════════════════════════════════════════════════

def _load_tracker() -> list:
    with _file_lock:
        if os.path.exists(TRACKER_FILE):
            try:
                with open(TRACKER_FILE, "r") as f:
                    return json.load(f)
            except Exception:
                return []
        return []


def _save_tracker(data: list):
    with _file_lock:
        with open(TRACKER_FILE, "w") as f:
            json.dump(data, f, indent=2)


def _load_queue() -> list:
    with _file_lock:
        if os.path.exists(QUEUE_FILE):
            try:
                with open(QUEUE_FILE, "r") as f:
                    return json.load(f)
            except Exception:
                return []
        return []


def _save_queue(data: list):
    with _file_lock:
        with open(QUEUE_FILE, "w") as f:
            json.dump(data, f, indent=2, default=str)


def _find_by_token(data: list, token: str) -> dict | None:
    for r in data:
        if r.get("tracking_token") == token or r.get("id") == token:
            return r
    return None


def _make_1x1_gif() -> bytes:
    return (
        b"GIF89a\x01\x00\x01\x00\x80\x00\x00"
        b"\xff\xff\xff\x00\x00\x00!\xf9\x04"
        b"\x01\x00\x00\x00\x00,\x00\x00\x00\x00"
        b"\x01\x00\x01\x00\x00\x02\x02L\x01\x00;"
    )


# ══════════════════════════════════════════════════════════════════════════════
# STATS
# ══════════════════════════════════════════════════════════════════════════════

def _compute_stats(data: list) -> dict:
    total = len(data)
    if total == 0:
        return {
            "total_sent": 0, "total_opened": 0, "total_clicked": 0,
            "total_converted": 0, "open_rate": 0, "click_rate": 0,
            "conversion_rate": 0, "avg_conversion_score": 0,
            "by_product": {}, "by_tone": {}, "records": [],
        }
    opened  = sum(1 for r in data if r.get("opened"))
    clicked = sum(1 for r in data if r.get("clicked"))
    conv    = sum(1 for r in data if r.get("converted"))
    avg_sc  = sum(r.get("conversion_score", 0) for r in data) / total

    by_product = defaultdict(lambda: {"sent": 0, "opened": 0, "clicked": 0, "converted": 0})
    by_tone    = defaultdict(lambda: {"sent": 0, "opened": 0, "clicked": 0, "converted": 0})
    for r in data:
        p = r.get("product", "Unknown")
        t = r.get("tone",    "Unknown")
        by_product[p]["sent"]      += 1
        by_product[p]["opened"]    += int(bool(r.get("opened")))
        by_product[p]["clicked"]   += int(bool(r.get("clicked")))
        by_product[p]["converted"] += int(bool(r.get("converted")))
        by_tone[t]["sent"]      += 1
        by_tone[t]["opened"]    += int(bool(r.get("opened")))
        by_tone[t]["clicked"]   += int(bool(r.get("clicked")))
        by_tone[t]["converted"] += int(bool(r.get("converted")))

    return {
        "total_sent":           total,
        "total_opened":         opened,
        "total_clicked":        clicked,
        "total_converted":      conv,
        "open_rate":            round(opened  / total * 100, 1),
        "click_rate":           round(clicked / total * 100, 1),
        "conversion_rate":      round(conv    / total * 100, 1),
        "avg_conversion_score": round(avg_sc, 3),
        "by_product":           dict(by_product),
        "by_tone":              dict(by_tone),
        "records":              data,
    }


# ══════════════════════════════════════════════════════════════════════════════
# CORS helper
# ══════════════════════════════════════════════════════════════════════════════

@app.after_request
def _cors(response):
    response.headers["Access-Control-Allow-Origin"]  = "*"
    response.headers["Access-Control-Allow-Headers"] = "Content-Type"
    return response


# ══════════════════════════════════════════════════════════════════════════════
# TRACKING ROUTES
# ══════════════════════════════════════════════════════════════════════════════

@app.route("/pixel/<token>.gif")
def tracking_pixel(token: str):
    """1×1 GIF — fires when email client loads it = open event."""
    data   = _load_tracker()
    record = _find_by_token(data, token)

    if record and not record.get("opened"):
        record["opened"]    = True
        record["opened_at"] = datetime.now().isoformat()
        record["status"]    = "opened"
        _save_tracker(data)
        print(f"📬 OPENED  → {record.get('customer_name')} <{record.get('email')}>")
        _broadcast("opened", {
            "email":            record.get("email"),
            "customer_name":    record.get("customer_name"),
            "product":          record.get("product"),
            "conversion_score": record.get("conversion_score"),
            "opened_at":        record["opened_at"],
            "stats":            _compute_stats(data),
        })

    return Response(
        _make_1x1_gif(),
        mimetype="image/gif",
        headers={
            "Cache-Control": "no-store, no-cache, must-revalidate, max-age=0",
            "Pragma":        "no-cache",
            "Expires":       "0",
        },
    )


@app.route("/click/<token>")
def track_click(token: str):
    """Record click + redirect customer to the CTA URL."""
    destination = unquote(request.args.get("url", "https://www.superbfsi.com"))
    data   = _load_tracker()
    record = _find_by_token(data, token)

    if record:
        changed = False
        if not record.get("opened"):
            record["opened"]    = True
            record["opened_at"] = datetime.now().isoformat()
            changed = True
        if not record.get("clicked"):
            record["clicked"]    = True
            record["clicked_at"] = datetime.now().isoformat()
            record["status"]     = "clicked"
            changed = True
        if changed:
            _save_tracker(data)
            print(f"🖱️  CLICKED → {record.get('customer_name')} <{record.get('email')}>")
            _broadcast("clicked", {
                "email":            record.get("email"),
                "customer_name":    record.get("customer_name"),
                "product":          record.get("product"),
                "conversion_score": record.get("conversion_score"),
                "clicked_at":       record["clicked_at"],
                "stats":            _compute_stats(data),
            })

    return redirect(destination, code=302)


@app.route("/convert/<token>")
def track_conversion(token: str):
    data   = _load_tracker()
    record = _find_by_token(data, token)

    if record and not record.get("converted"):
        if not record.get("clicked"):
            record["clicked"]    = True
            record["clicked_at"] = datetime.now().isoformat()
        record["converted"]    = True
        record["converted_at"] = datetime.now().isoformat()
        record["status"]       = "converted"
        _save_tracker(data)
        print(f"✅ CONVERTED → {record.get('customer_name')} <{record.get('email')}>")
        _broadcast("converted", {
            "email":            record.get("email"),
            "customer_name":    record.get("customer_name"),
            "product":          record.get("product"),
            "conversion_score": record.get("conversion_score"),
            "converted_at":     record["converted_at"],
            "stats":            _compute_stats(data),
        })

    return jsonify({"status": "ok"})


@app.route("/feedback/<token>/<signal>")
def record_feedback(token: str, signal: str):
    VALID = {"helpful", "not_useful", "unsubscribe"}
    if signal not in VALID:
        return jsonify({"error": "invalid signal"}), 400

    data   = _load_tracker()
    record = _find_by_token(data, token)

    if record:
        record[f"feedback_{signal}"]    = True
        record[f"feedback_{signal}_at"] = datetime.now().isoformat()
        if signal == "unsubscribe":
            record["unsubscribed"] = True
            record["status"]       = "unsubscribed"
        _save_tracker(data)
        print(f"💬 FEEDBACK [{signal}] → {record.get('customer_name')}")
        _broadcast("feedback", {
            "email":         record.get("email"),
            "customer_name": record.get("customer_name"),
            "signal":        signal,
        })

        try:
            sys.path.insert(0, BASE_DIR)
            from feedback.feedback_store import get_feedback_store
            store = get_feedback_store()
            store.record(
                email             = record.get("email", ""),
                customer_name     = record.get("customer_name", ""),
                signal            = signal,
                predicted_product = record.get("product", ""),
                predicted_tone    = record.get("tone", ""),
                predicted_time    = record.get("send_time", ""),
                conversion_score  = record.get("conversion_score", 0.5),
                source            = "explicit",
            )
        except Exception as e:
            print(f"⚠️  feedback store: {e}")

    pages = {
        "helpful":     "<h2 style='font-family:Arial;color:#2e7d32;text-align:center;margin-top:80px'>Thank you! 😊</h2><p style='text-align:center;font-family:Arial;color:#555'>We'll keep improving our recommendations.</p>",
        "not_useful":  "<h2 style='font-family:Arial;color:#e65100;text-align:center;margin-top:80px'>Thanks for letting us know 🙏</h2><p style='text-align:center;font-family:Arial;color:#555'>We'll send you more relevant emails.</p>",
        "unsubscribe": "<h2 style='font-family:Arial;color:#555;text-align:center;margin-top:80px'>You've been unsubscribed ✓</h2><p style='text-align:center;font-family:Arial;color:#888'>No more marketing emails from us.</p>",
    }
    return pages.get(signal, "<p>Feedback recorded. Thank you.</p>")


# ══════════════════════════════════════════════════════════════════════════════
# API ROUTES
# ══════════════════════════════════════════════════════════════════════════════

@app.route("/api/stats")
def api_stats():
    return jsonify(_compute_stats(_load_tracker()))


@app.route("/api/events")
def api_events():
    return jsonify(_load_tracker())


@app.route("/api/queue")
def api_queue():
    items  = _load_queue()
    total  = len(items)
    queued = sum(1 for i in items if i.get("status") == "queued")
    sent   = sum(1 for i in items if i.get("status") == "sent")
    failed = sum(1 for i in items if i.get("status") == "failed")
    return jsonify({
        "total": total, "queued": queued, "sent": sent, "failed": failed,
        "items": items,
    })


@app.route("/api/queue/reschedule", methods=["POST"])
def api_reschedule():
    """Unstick any stale queued emails — reschedules them to fire in 10s."""
    items = _load_queue()
    now   = datetime.now()
    fixed = 0
    for item in items:
        if item.get("status") == "queued":
            try:
                if datetime.fromisoformat(item["scheduled_at"]) < now:
                    item["scheduled_at"] = (now + timedelta(seconds=10)).isoformat()
                    fixed += 1
            except Exception:
                item["scheduled_at"] = (now + timedelta(seconds=10)).isoformat()
                fixed += 1
    _save_queue(items)
    print(f"🔧 Rescheduled {fixed} stale queued emails")
    _broadcast("reschedule", {"fixed": fixed})
    return jsonify({"fixed": fixed})


@app.route("/api/queue/send-now", methods=["POST"])
def api_send_now():
    """Force-send all queued emails right now."""
    data  = request.get_json() or {}
    token = data.get("token")

    items   = _load_queue()
    to_send = [i for i in items if i.get("status") == "queued"]
    if token:
        to_send = [i for i in to_send if i.get("id") == token or i.get("tracking_token") == token]

    results = []
    for item in to_send:
        ok, msg = _send_email_smtp(
            receiver_email = item["email"],
            subject        = item["subject"],
            body           = item["body"],
            tracking_token = item["tracking_token"],
            cta_url        = item.get("cta_url", "https://superbfsi.com"),
        )
        for q in items:
            if q.get("id") == item.get("id"):
                q["status"]  = "sent" if ok else "failed"
                q["sent_at"] = datetime.now().isoformat() if ok else None
                q["error"]   = None if ok else msg
                break

        if ok:
            tracker = _load_tracker()
            tracker = [r for r in tracker if r.get("email") != item["email"]]
            tracker.append({
                "email":            item["email"],
                "customer_name":    item["customer_name"],
                "product":          item.get("product", ""),
                "tone":             item.get("tone", ""),
                "send_time":        item.get("best_time", ""),
                "conversion_score": item.get("conversion_score", 0),
                "tracking_token":   item["tracking_token"],
                "subject":          item.get("subject", ""),
                "sent_at":          datetime.now().isoformat(),
                "opened":    False, "opened_at":    None,
                "clicked":   False, "clicked_at":   None,
                "converted": False, "converted_at": None,
                "status":           "sent",
            })
            _save_tracker(tracker)
            _broadcast("sent", {
                "email":         item["email"],
                "customer_name": item["customer_name"],
                "product":       item.get("product", ""),
                "stats":         _compute_stats(tracker),
            })

        results.append({"email": item["email"], "ok": ok, "msg": msg})

    _save_queue(items)
    return jsonify({"sent": len([r for r in results if r["ok"]]), "results": results})


@app.route("/api/tracker/record", methods=["POST"])
def api_record_sent():
    """Called by Streamlit to register a sent email in the tracker."""
    body    = request.get_json() or {}
    tracker = _load_tracker()
    tracker = [r for r in tracker if r.get("email") != body.get("email")]
    record  = {
        "email":            body.get("email", ""),
        "customer_name":    body.get("customer_name", ""),
        "product":          body.get("product", ""),
        "tone":             body.get("tone", ""),
        "send_time":        body.get("send_time", ""),
        "conversion_score": body.get("conversion_score", 0),
        "tracking_token":   body.get("tracking_token", uuid.uuid4().hex),
        "subject":          body.get("subject", ""),
        "sent_at":          datetime.now().isoformat(),
        "opened":    False, "opened_at":    None,
        "clicked":   False, "clicked_at":   None,
        "converted": False, "converted_at": None,
        "status":           "sent",
    }
    tracker.append(record)
    _save_tracker(tracker)
    _broadcast("sent", {
        "email":         record["email"],
        "customer_name": record["customer_name"],
        "product":       record["product"],
        "stats":         _compute_stats(tracker),
    })
    return jsonify({"status": "ok"})


@app.route("/health")
def health():
    q = _load_queue()
    return jsonify({
        "status": "ok",
        "server": "SuperBFSI Unified Backend",
        "port":   PORT,
        "queue": {
            "queued": sum(1 for i in q if i.get("status") == "queued"),
            "sent":   sum(1 for i in q if i.get("status") == "sent"),
        },
    })


# ══════════════════════════════════════════════════════════════════════════════
# SERVER-SENT EVENTS  — browser connects once, gets pushed events forever
# ══════════════════════════════════════════════════════════════════════════════

@app.route("/stream")
def stream():
    def event_generator():
        q: queue.Queue = queue.Queue(maxsize=200)
        with _sse_lock:
            _sse_clients.append(q)
        try:
            # Send full state snapshot immediately on connect
            stats = _compute_stats(_load_tracker())
            yield f"data: {json.dumps({'type': 'connected', 'data': stats})}\n\n"

            while True:
                try:
                    payload = q.get(timeout=25)
                    yield f"data: {payload}\n\n"
                except queue.Empty:
                    yield ": keepalive\n\n"
        except GeneratorExit:
            pass
        finally:
            with _sse_lock:
                if q in _sse_clients:
                    _sse_clients.remove(q)

    return Response(
        event_generator(),
        mimetype="text/event-stream",
        headers={
            "Cache-Control":     "no-cache",
            "X-Accel-Buffering": "no",
            "Connection":        "keep-alive",
        },
    )


# ══════════════════════════════════════════════════════════════════════════════
# LIVE DASHBOARD HTML  (open http://localhost:5001/dashboard)
# ══════════════════════════════════════════════════════════════════════════════

DASHBOARD_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>SuperBFSI — Live Email Tracker</title>
<link href="https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@400;600;700&family=JetBrains+Mono:wght@400;600&display=swap" rel="stylesheet">
<style>
  :root {
    --bg:#0a0f1e; --card:#111827; --border:#1e2d45; --accent:#3b82f6;
    --green:#22c55e; --yellow:#f59e0b; --red:#ef4444; --text:#e2e8f0; --muted:#64748b;
  }
  *{box-sizing:border-box;margin:0;padding:0}
  body{font-family:'Space Grotesk',sans-serif;background:var(--bg);color:var(--text);min-height:100vh}

  header{background:linear-gradient(135deg,#0f172a,#1e3a5f);border-bottom:1px solid var(--border);
    padding:16px 28px;display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap}
  header h1{font-size:20px;font-weight:700;letter-spacing:-.5px}
  header h1 span{color:var(--accent)}
  .live-badge{display:flex;align-items:center;gap:8px;font-size:13px;color:var(--green);font-weight:600}
  .status-dot{width:10px;height:10px;border-radius:50%;background:var(--green);
    box-shadow:0 0 8px var(--green);animation:pulse 2s infinite;display:inline-block}
  @keyframes pulse{0%,100%{opacity:1}50%{opacity:.4}}
  .conn-status{font-size:11px;padding:3px 10px;border-radius:20px;background:rgba(34,197,94,.1);color:var(--green)}
  .conn-status.disconnected{background:rgba(239,68,68,.1);color:var(--red)}

  .kpi-row{display:grid;grid-template-columns:repeat(4,1fr);gap:14px;padding:20px 28px 0}
  .kpi{background:var(--card);border:1px solid var(--border);border-radius:12px;padding:18px 20px;transition:transform .2s,border-color .2s}
  .kpi:hover{transform:translateY(-2px);border-color:var(--accent)}
  .kpi .label{font-size:11px;color:var(--muted);text-transform:uppercase;letter-spacing:.8px;margin-bottom:8px}
  .kpi .value{font-size:34px;font-weight:700;line-height:1;font-family:'JetBrains Mono',monospace;transition:all .3s}
  .kpi .rate{font-size:12px;color:var(--muted);margin-top:4px}
  .kpi.blue  {border-left:3px solid var(--accent)}
  .kpi.yellow{border-left:3px solid var(--yellow)}
  .kpi.green {border-left:3px solid var(--green)}
  .kpi.purple{border-left:3px solid #a855f7}
  .kpi .value.flash{animation:numFlash .5s ease}
  @keyframes numFlash{0%{color:var(--green)}100%{color:inherit}}

  .content{display:grid;grid-template-columns:1fr 360px;gap:18px;padding:18px 28px}

  .panel{background:var(--card);border:1px solid var(--border);border-radius:12px;overflow:hidden}
  .panel-header{padding:14px 18px;border-bottom:1px solid var(--border);font-weight:600;font-size:13px;display:flex;align-items:center;gap:8px}

  table{width:100%;border-collapse:collapse;font-size:12.5px}
  th{padding:9px 14px;text-align:left;color:var(--muted);font-weight:600;font-size:10px;text-transform:uppercase;letter-spacing:.6px;border-bottom:1px solid var(--border)}
  td{padding:11px 14px;border-bottom:1px solid rgba(30,45,69,.5)}
  tr:last-child td{border-bottom:none}
  tr.flash-row{animation:rowFlash .8s ease}
  @keyframes rowFlash{0%{background:rgba(59,130,246,.2)}100%{background:transparent}}

  .badge{display:inline-block;padding:3px 9px;border-radius:20px;font-size:10px;font-weight:700;text-transform:uppercase;letter-spacing:.5px}
  .badge.sent     {background:rgba(100,116,139,.15);color:var(--muted)}
  .badge.opened   {background:rgba(245,158,11,.15);color:var(--yellow)}
  .badge.clicked  {background:rgba(59,130,246,.15);color:var(--accent)}
  .badge.converted{background:rgba(34,197,94,.15);color:var(--green)}
  .badge.failed   {background:rgba(239,68,68,.15);color:var(--red)}
  .badge.queued   {background:rgba(100,116,139,.1);color:var(--muted)}

  .feed{max-height:500px;overflow-y:auto}
  .feed::-webkit-scrollbar{width:3px}
  .feed::-webkit-scrollbar-thumb{background:var(--border);border-radius:2px}
  .event-item{padding:11px 14px;border-bottom:1px solid rgba(30,45,69,.4);display:flex;align-items:flex-start;gap:10px;animation:slideIn .35s ease}
  @keyframes slideIn{from{opacity:0;transform:translateX(16px)}to{opacity:1;transform:translateX(0)}}
  .event-icon{font-size:16px;flex-shrink:0;margin-top:2px}
  .event-name{font-weight:600;font-size:12px}
  .event-detail{font-size:11px;color:var(--muted);margin-top:1px}
  .event-time{font-size:10px;color:var(--muted);font-family:'JetBrains Mono';margin-top:3px}

  .queue-bar{display:flex;align-items:center;gap:8px;padding:12px 16px;border-bottom:1px solid var(--border);flex-wrap:wrap}
  .q-pill{padding:4px 12px;border-radius:20px;font-size:11px;font-weight:600}
  .q-pill.queued{background:rgba(245,158,11,.1);color:var(--yellow)}
  .q-pill.sent  {background:rgba(34,197,94,.1);color:var(--green)}
  .q-pill.failed{background:rgba(239,68,68,.1);color:var(--red)}

  .btn{padding:6px 16px;border-radius:8px;font-size:11px;font-weight:600;cursor:pointer;font-family:'Space Grotesk',sans-serif;transition:all .2s;border:none}
  .btn-primary{background:var(--accent);color:#fff}
  .btn-primary:hover{background:#2563eb}
  .btn-primary:disabled{background:var(--muted);cursor:not-allowed}
  .btn-warn{background:rgba(245,158,11,.15);color:var(--yellow);border:1px solid rgba(245,158,11,.3)}
  .btn-warn:hover{background:rgba(245,158,11,.25)}
  .btn-group{margin-left:auto;display:flex;gap:6px}

  .toast-container{position:fixed;top:80px;right:22px;z-index:1000;display:flex;flex-direction:column;gap:8px}
  .toast{background:var(--card);border:1px solid var(--border);border-radius:10px;padding:13px 16px;
    min-width:270px;max-width:340px;box-shadow:0 8px 32px rgba(0,0,0,.4);animation:toastIn .4s ease;display:flex;gap:10px;align-items:flex-start}
  @keyframes toastIn{from{opacity:0;transform:translateY(-16px)}to{opacity:1;transform:translateY(0)}}
  .toast.leaving{animation:toastOut .4s ease forwards}
  @keyframes toastOut{to{opacity:0;transform:translateX(110%)}}
  .toast .t-icon{font-size:20px;flex-shrink:0}
  .toast .t-title{font-weight:700;font-size:12px}
  .toast .t-body{font-size:11px;color:var(--muted);margin-top:2px}
  .toast.opened  {border-left:3px solid var(--yellow)}
  .toast.clicked {border-left:3px solid var(--accent)}
  .toast.converted{border-left:3px solid var(--green)}
  .toast.sent    {border-left:3px solid var(--muted)}

  .empty-state{padding:24px;color:var(--muted);font-size:12px;text-align:center}

  @media(max-width:900px){
    .kpi-row{grid-template-columns:repeat(2,1fr)}
    .content{grid-template-columns:1fr}
  }
</style>
</head>
<body>
<header>
  <h1>SuperBFSI <span>Live Email Tracker</span></h1>
  <div style="display:flex;align-items:center;gap:14px">
    <span class="conn-status" id="conn-status">Connecting…</span>
    <div class="live-badge"><div class="status-dot"></div> LIVE</div>
  </div>
</header>

<div class="kpi-row">
  <div class="kpi blue">
    <div class="label">Emails Sent</div>
    <div class="value" id="kpi-sent">0</div>
    <div class="rate">total delivered</div>
  </div>
  <div class="kpi yellow">
    <div class="label">Opened</div>
    <div class="value" id="kpi-opened">0</div>
    <div class="rate" id="kpi-open-rate">—% open rate</div>
  </div>
  <div class="kpi blue" style="border-left-color:#60a5fa">
    <div class="label">Clicked</div>
    <div class="value" id="kpi-clicked">0</div>
    <div class="rate" id="kpi-click-rate">—% click rate</div>
  </div>
  <div class="kpi green">
    <div class="label">Converted</div>
    <div class="value" id="kpi-converted">0</div>
    <div class="rate" id="kpi-conv-rate">—% conversion</div>
  </div>
</div>

<div class="content">
  <!-- Customer table -->
  <div class="panel">
    <div class="panel-header">📋 Customer Email Status <span id="record-count" style="color:var(--muted);font-size:11px;margin-left:auto"></span></div>
    <div style="overflow:auto;max-height:540px">
      <table>
        <thead><tr>
          <th>Customer</th><th>Product</th><th>Score</th>
          <th>Status</th><th>Sent</th><th>Last Event</th>
        </tr></thead>
        <tbody id="tracker-body"></tbody>
      </table>
    </div>
  </div>

  <!-- Right column -->
  <div style="display:flex;flex-direction:column;gap:14px">
    <!-- Event feed -->
    <div class="panel">
      <div class="panel-header">⚡ Real-Time Events</div>
      <div class="feed" id="event-feed">
        <div class="empty-state">Waiting for customer interactions…</div>
      </div>
    </div>

    <!-- Queue -->
    <div class="panel">
      <div class="panel-header">⏰ Email Queue</div>
      <div class="queue-bar">
        <span class="q-pill queued" id="q-queued">0 queued</span>
        <span class="q-pill sent"   id="q-sent">0 sent</span>
        <span class="q-pill failed" id="q-failed">0 failed</span>
        <div class="btn-group">
          <button class="btn btn-warn" id="reschedule-btn" onclick="rescheduleAll()" title="Unstick stuck queued emails">🔄 Unstick</button>
          <button class="btn btn-primary" id="send-now-btn" onclick="sendNow()">▶ Send Now</button>
        </div>
      </div>
      <div style="max-height:180px;overflow-y:auto">
        <table>
          <thead><tr><th>Customer</th><th>Product</th><th>Status</th></tr></thead>
          <tbody id="queue-body"></tbody>
        </table>
      </div>
    </div>
  </div>
</div>

<div class="toast-container" id="toasts"></div>

<script>
const ICONS = {sent:'📧',opened:'👁️',clicked:'🖱️',converted:'✅',feedback:'💬',failed:'❌',reschedule:'🔄'};

let records = {};   // token → record

// ── KPI update ──────────────────────────────────────────────────────────────
function updateKPIs(stats) {
  function set(id, val) {
    const el = document.getElementById(id);
    if (el && el.textContent != String(val)) {
      el.textContent = val;
      el.classList.remove('flash'); void el.offsetWidth; el.classList.add('flash');
    }
  }
  set('kpi-sent',      stats.total_sent      || 0);
  set('kpi-opened',    stats.total_opened    || 0);
  set('kpi-clicked',   stats.total_clicked   || 0);
  set('kpi-converted', stats.total_converted || 0);
  document.getElementById('kpi-open-rate').textContent  = (stats.open_rate  || 0) + '% open rate';
  document.getElementById('kpi-click-rate').textContent = (stats.click_rate || 0) + '% click rate';
  document.getElementById('kpi-conv-rate').textContent  = (stats.conversion_rate || 0) + '% conversion';
}

// ── Table ────────────────────────────────────────────────────────────────────
function statusBadge(s) {
  const map = {sent:'📧 Sent',opened:'👁️ Opened',clicked:'🖱️ Clicked',
               converted:'✅ Converted',failed:'❌ Failed',queued:'⏳ Queued'};
  return `<span class="badge ${s}">${map[s]||s}</span>`;
}
function fmt(ts) {
  if (!ts) return '—';
  return new Date(ts).toLocaleTimeString();
}

function renderTable(recs) {
  const sorted = [...recs].sort((a,b) => (b.conversion_score||0)-(a.conversion_score||0));
  const tbody = document.getElementById('tracker-body');
  tbody.innerHTML = sorted.map(r => `
    <tr id="row-${r.tracking_token}">
      <td style="font-weight:600">${r.customer_name||'—'}<br>
        <span style="color:var(--muted);font-size:10px;font-weight:400">${r.email||''}</span></td>
      <td style="font-size:11px">${r.product||'—'}</td>
      <td style="font-family:'JetBrains Mono';font-size:11px">${(r.conversion_score||0).toFixed(2)}</td>
      <td>${statusBadge(r.status||'sent')}</td>
      <td style="color:var(--muted);font-size:10px">${fmt(r.sent_at)}</td>
      <td style="color:var(--muted);font-size:10px">${fmt(r.converted_at||r.clicked_at||r.opened_at)}</td>
    </tr>
  `).join('');
  document.getElementById('record-count').textContent = recs.length + ' customers';
}

function flashRow(token) {
  const row = document.getElementById('row-' + token);
  if (row) { row.classList.remove('flash-row'); void row.offsetWidth; row.classList.add('flash-row'); }
}

// ── Event feed ───────────────────────────────────────────────────────────────
function addFeedEvent(type, data) {
  const feed = document.getElementById('event-feed');
  const placeholder = feed.querySelector('.empty-state');
  if (placeholder) placeholder.remove();

  const item = document.createElement('div');
  item.className = 'event-item';
  const name = data.customer_name || data.email || '—';
  const details = {
    opened:    `opened the email · ${data.product||''}`,
    clicked:   `clicked the CTA link · ${data.product||''}`,
    converted: `🎉 CONVERTED! · ${data.product||''}`,
    sent:      `email delivered · ${data.product||''}`,
    feedback:  `feedback: ${data.signal||''}`,
    reschedule:`${data.fixed||0} emails rescheduled`,
  };
  item.innerHTML = `
    <div class="event-icon">${ICONS[type]||'•'}</div>
    <div>
      <div class="event-name">${name}</div>
      <div class="event-detail">${details[type]||type}</div>
      <div class="event-time">${new Date().toLocaleTimeString()}</div>
    </div>`;
  feed.insertBefore(item, feed.firstChild);
  while (feed.children.length > 60) feed.removeChild(feed.lastChild);
}

// ── Toasts ───────────────────────────────────────────────────────────────────
function showToast(type, data) {
  const container = document.getElementById('toasts');
  const toast = document.createElement('div');
  toast.className = 'toast ' + type;
  const name = data.customer_name || '—';
  const msgs = {
    opened:    {icon:'👁️', title:`${name} opened the email`,    body:`Product: ${data.product||''}`},
    clicked:   {icon:'🖱️', title:`${name} clicked the link`,   body:`Product: ${data.product||''} · Score: ${(data.conversion_score||0).toFixed(2)}`},
    converted: {icon:'✅', title:`🎉 ${name} CONVERTED!`,       body:`Product: ${data.product||''} · Score: ${(data.conversion_score||0).toFixed(2)}`},
    sent:      {icon:'📧', title:`Email sent to ${name}`,       body:`Product: ${data.product||''}`},
  };
  const m = msgs[type] || {icon:'•', title: type, body:''};
  toast.innerHTML = `<div class="t-icon">${m.icon}</div><div><div class="t-title">${m.title}</div><div class="t-body">${m.body}</div></div>`;
  container.appendChild(toast);
  setTimeout(() => { toast.classList.add('leaving'); setTimeout(() => toast.remove(), 400); }, 5000);
}

// ── Queue ─────────────────────────────────────────────────────────────────────
function updateQueue() {
  fetch('/api/queue').then(r=>r.json()).then(q => {
    document.getElementById('q-queued').textContent = q.queued + ' queued';
    document.getElementById('q-sent').textContent   = q.sent   + ' sent';
    document.getElementById('q-failed').textContent = q.failed + ' failed';
    document.getElementById('send-now-btn').disabled = q.queued === 0;

    const tbody = document.getElementById('queue-body');
    tbody.innerHTML = (q.items||[]).slice(0,25).map(i => `
      <tr>
        <td style="font-weight:600;font-size:11px">${i.customer_name||'—'}</td>
        <td style="font-size:11px">${i.product||'—'}</td>
        <td>${statusBadge(i.status||'queued')}</td>
      </tr>`).join('');
  }).catch(()=>{});
}

function sendNow() {
  const btn = document.getElementById('send-now-btn');
  btn.disabled = true;
  btn.textContent = '⏳ Sending…';
  fetch('/api/queue/send-now', {method:'POST', headers:{'Content-Type':'application/json'}, body:'{}'})
    .then(r=>r.json())
    .then(d => {
      btn.textContent = `✅ Sent ${d.sent}`;
      updateQueue();
      setTimeout(()=>{ btn.textContent='▶ Send Now'; updateQueue(); }, 3000);
    })
    .catch(()=>{ btn.textContent='▶ Send Now'; btn.disabled=false; });
}

function rescheduleAll() {
  const btn = document.getElementById('reschedule-btn');
  btn.disabled = true;
  btn.textContent = '⏳…';
  fetch('/api/queue/reschedule', {method:'POST', headers:{'Content-Type':'application/json'}, body:'{}'})
    .then(r=>r.json())
    .then(d => {
      btn.textContent = `✅ Fixed ${d.fixed}`;
      updateQueue();
      setTimeout(()=>{ btn.textContent='🔄 Unstick'; btn.disabled=false; }, 3000);
    })
    .catch(()=>{ btn.textContent='🔄 Unstick'; btn.disabled=false; });
}

// ── SSE ───────────────────────────────────────────────────────────────────────
function connectSSE() {
  const statusEl = document.getElementById('conn-status');
  const es = new EventSource('/stream');

  es.onopen = () => {
    statusEl.textContent = 'Connected';
    statusEl.className = 'conn-status';
  };

  es.onmessage = (e) => {
    const msg  = JSON.parse(e.data);
    const type = msg.type;
    const data = msg.data || {};

    if (type === 'connected' || type === 'stats_update') {
      // Full snapshot — render everything
      const recs = data.records || [];
      recs.forEach(r => { records[r.tracking_token || r.email] = r; });
      renderTable(recs);
      updateKPIs(data);
      if (type === 'connected') updateQueue();
      return;
    }

    if (['opened','clicked','converted','sent'].includes(type)) {
      showToast(type, data);
      addFeedEvent(type, data);
      if (data.stats) {
        updateKPIs(data.stats);
        if (data.stats.records) {
          data.stats.records.forEach(r => { records[r.tracking_token || r.email] = r; });
          renderTable(data.stats.records);
          if (data.tracking_token) flashRow(data.tracking_token);
          // flash by finding from stats records
          const found = data.stats.records.find(r=>r.email===data.email);
          if (found) flashRow(found.tracking_token);
        }
      }
      updateQueue();
    } else if (type === 'feedback') {
      addFeedEvent('feedback', data);
    } else if (type === 'reschedule') {
      addFeedEvent('reschedule', data);
      updateQueue();
    }
  };

  es.onerror = () => {
    statusEl.textContent = 'Reconnecting…';
    statusEl.className = 'conn-status disconnected';
    es.close();
    setTimeout(connectSSE, 3000);
  };
}

connectSSE();
updateQueue();
setInterval(updateQueue, 15000);  // periodic fallback refresh
</script>
</body>
</html>"""


@app.route("/dashboard")
def live_dashboard():
    return DASHBOARD_HTML


# ══════════════════════════════════════════════════════════════════════════════
# SMTP HELPER
# ══════════════════════════════════════════════════════════════════════════════

def _build_html(body_text: str, token: str, cta_url: str = "https://www.superbfsi.com") -> str:
    pixel_url   = f"{TRACKING_URL}/pixel/{token}.gif"
    tracked_cta = f"{TRACKING_URL}/click/{token}?url={cta_url}"
    html_body   = (body_text.replace("&","&amp;").replace("<","&lt;")
                   .replace(">","&gt;").replace("\n","<br>"))

    return f"""<!DOCTYPE html>
<html><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<style>
body{{font-family:Arial,sans-serif;background:#f4f6f9;margin:0;padding:0}}
.wrapper{{max-width:600px;margin:30px auto;background:#fff;border-radius:10px;overflow:hidden;box-shadow:0 2px 12px rgba(0,0,0,.08)}}
.header{{background:linear-gradient(135deg,#1a237e,#1565c0);padding:28px 32px}}
.header h1{{color:#fff;margin:0;font-size:22px;letter-spacing:.5px}}
.header p{{color:#bbdefb;margin:4px 0 0;font-size:13px}}
.body{{padding:32px;color:#333;font-size:15px;line-height:1.7}}
.cta-wrap{{text-align:center;margin:32px 0 20px}}
.cta-btn{{display:inline-block;background:#1565c0;color:#fff!important;text-decoration:none;padding:14px 36px;border-radius:6px;font-size:15px;font-weight:bold}}
.footer{{background:#f0f4ff;padding:18px 32px;text-align:center;font-size:12px;color:#888;border-top:1px solid #e8ecf4}}
.footer a{{color:#1565c0;text-decoration:none}}
</style></head><body>
<div class="wrapper">
  <div class="header"><h1>SuperBFSI</h1><p>Personalised Financial Guidance</p></div>
  <div class="body">{html_body}</div>
  <div class="cta-wrap"><a href="{tracked_cta}" class="cta-btn">Learn More →</a></div>
  <div style="text-align:center;padding:10px 32px;font-size:12px;color:#aaa">
    <a href="{TRACKING_URL}/feedback/{token}/helpful"
       style="margin:0 6px;padding:6px 14px;border-radius:20px;background:#e8f5e9;color:#2e7d32;text-decoration:none;font-size:12px">👍 Helpful</a>
    <a href="{TRACKING_URL}/feedback/{token}/not_useful"
       style="margin:0 6px;padding:6px 14px;border-radius:20px;background:#fff3e0;color:#e65100;text-decoration:none;font-size:12px">👎 Not useful</a>
    <a href="{TRACKING_URL}/feedback/{token}/unsubscribe"
       style="margin:0 6px;padding:6px 14px;border-radius:20px;background:#fafafa;color:#999;text-decoration:none;font-size:12px">🚫 Unsubscribe</a>
  </div>
  <div class="footer">
    <p>SuperBFSI Financial Services | <a href="{TRACKING_URL}/feedback/{token}/unsubscribe">Unsubscribe</a></p>
  </div>
</div>
<img src="{pixel_url}" width="1" height="1" alt="" style="display:none;border:0;width:1px;height:1px" border="0">
</body></html>"""


def _send_email_smtp(
    receiver_email: str,
    subject: str,
    body: str,
    tracking_token: str | None = None,
    cta_url: str = "https://www.superbfsi.com",
) -> tuple[bool, str]:
    if not tracking_token:
        tracking_token = uuid.uuid4().hex

    if DEMO_MODE:
        return True, f"[DEMO MODE] Would send to {receiver_email} (no real email sent)"

    if not SENDER_EMAIL:
        return False, "EMAIL_ADDRESS not set in .env"
    if not APP_PASSWORD:
        return False, "EMAIL_PASSWORD not set in .env"
    if len(APP_PASSWORD) != 16:
        return False, f"App Password is {len(APP_PASSWORD)} chars — need exactly 16"

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"]    = f"SuperBFSI <{SENDER_EMAIL}>"
    msg["To"]      = receiver_email
    msg.attach(MIMEText(body, "plain"))
    msg.attach(MIMEText(_build_html(body, tracking_token, cta_url), "html"))

    try:
        with smtplib.SMTP("smtp.gmail.com", 587, timeout=20) as s:
            s.ehlo(); s.starttls(); s.ehlo()
            s.login(SENDER_EMAIL, APP_PASSWORD)
            s.send_message(msg)
        return True, f"Sent to {receiver_email}"
    except smtplib.SMTPAuthenticationError:
        return False, "Gmail auth failed — App Password wrong or expired"
    except smtplib.SMTPRecipientsRefused:
        return False, f"Recipient refused: {receiver_email}"
    except TimeoutError:
        return False, "Connection timed out"
    except Exception as e:
        return False, str(e)


# ══════════════════════════════════════════════════════════════════════════════
# BACKGROUND EMAIL SCHEDULER  (checks every 10s, auto-unsticks stale items)
# ══════════════════════════════════════════════════════════════════════════════

def _unstick_stale_queue():
    """On startup: reschedule any past-due 'queued' emails to fire in 10s."""
    items = _load_queue()
    now   = datetime.now()
    fixed = 0
    for item in items:
        if item.get("status") == "queued":
            try:
                if datetime.fromisoformat(item["scheduled_at"]) < now:
                    item["scheduled_at"] = (now + timedelta(seconds=10)).isoformat()
                    fixed += 1
                    print(f"  🔧 Rescheduled stale: {item.get('customer_name')}")
            except Exception:
                item["scheduled_at"] = (now + timedelta(seconds=10)).isoformat()
                fixed += 1
    if fixed:
        _save_queue(items)
        print(f"⏰ Unstuck {fixed} stale queued email(s) — sending in ~10s")


def _scheduler_loop():
    print("⏰ Email scheduler started — checking every 10s")
    while True:
        try:
            _process_due_emails()
        except Exception as e:
            print(f"⚠️  Scheduler error: {e}")
        time.sleep(10)


def _process_due_emails():
    if not _send_lock.acquire(blocking=False):
        return   # already running
    try:
        items = _load_queue()
        now   = datetime.now()
        due   = [i for i in items if i.get("status") == "queued"
                 and datetime.fromisoformat(i["scheduled_at"]) <= now]

        if not due:
            return

        print(f"\n⏰ Scheduler: {len(due)} email(s) due")
        tracker         = _load_tracker()
        changed_queue   = False
        changed_tracker = False

        for item in due:
            name  = item["customer_name"]
            email = item["email"]
            token = item["tracking_token"]
            print(f"  📧 Sending to {name} <{email}>")

            ok, msg = _send_email_smtp(
                receiver_email = email,
                subject        = item["subject"],
                body           = item["body"],
                tracking_token = token,
                cta_url        = item.get("cta_url", "https://superbfsi.com"),
            )

            for q in items:
                if q.get("id") == item.get("id") or q.get("tracking_token") == token:
                    q["status"]  = "sent" if ok else "failed"
                    q["sent_at"] = datetime.now().isoformat() if ok else None
                    q["error"]   = None if ok else msg
                    break
            changed_queue = True

            if ok:
                print(f"  ✅ Sent → {name}")
                tracker = [r for r in tracker if r.get("email") != email]
                tracker.append({
                    "email":            email,
                    "customer_name":    name,
                    "product":          item.get("product", ""),
                    "tone":             item.get("tone", ""),
                    "send_time":        item.get("best_time", ""),
                    "conversion_score": item.get("conversion_score", 0),
                    "tracking_token":   token,
                    "subject":          item.get("subject", ""),
                    "sent_at":          datetime.now().isoformat(),
                    "opened":    False, "opened_at":    None,
                    "clicked":   False, "clicked_at":   None,
                    "converted": False, "converted_at": None,
                    "status":           "sent",
                })
                changed_tracker = True
                _broadcast("sent", {
                    "email":         email,
                    "customer_name": name,
                    "product":       item.get("product", ""),
                    "stats":         _compute_stats(tracker),
                })
            else:
                print(f"  ❌ Failed → {name}: {msg}")

        if changed_queue:
            _save_queue(items)
        if changed_tracker:
            _save_tracker(tracker)
            _broadcast("stats_update", _compute_stats(tracker))
    finally:
        _send_lock.release()


# ══════════════════════════════════════════════════════════════════════════════
# STARTUP
# ══════════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    # Unstick any stale queued emails left from a previous run
    _unstick_stale_queue()

    # Start background scheduler thread
    t = threading.Thread(target=_scheduler_loop, daemon=True)
    t.start()

    bar = "=" * 62
    creds_ok = len(APP_PASSWORD) == 16 and bool(SENDER_EMAIL)
    print(f"\n{bar}")
    print(f"  🚀  SuperBFSI Unified Real-Time Backend")
    print(f"{bar}")
    print(f"  Running on     : http://localhost:{PORT}")
    print(f"  Live Dashboard : http://localhost:{PORT}/dashboard   ← open this!")
    print(f"  Stats API      : http://localhost:{PORT}/api/stats")
    print(f"  Queue API      : http://localhost:{PORT}/api/queue")
    print(f"  SSE Stream     : http://localhost:{PORT}/stream")
    print(f"{bar}")
    print(f"  Sender email   : {SENDER_EMAIL or '⚠️  NOT SET'}")
    print(f"  App Password   : {'✅ Set (16 chars)' if creds_ok else '⚠️  NOT SET or wrong length'}")
    print(f"  Schedule mode  : {'IMMEDIATE (~10s)' if SCHEDULE_NOW else 'Time windows (6AM/12PM/7PM)'}")
    print(f"{bar}\n")

    app.run(host="0.0.0.0", port=PORT, debug=False, threaded=True)
