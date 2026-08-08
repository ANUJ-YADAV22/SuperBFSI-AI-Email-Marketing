"""
tracker/tracking_server.py
===========================
Real-time email tracking server (Flask) with Windows desktop notifications.

Every time a customer opens or clicks an email, a Windows toast notification
pops up on YOUR screen instantly showing:
  - Customer name
  - What they did (opened / clicked / converted)
  - Their conversion score
  - Live campaign open rate, click rate, conversion rate

Endpoints:
  GET /pixel/<token>.gif     → 1x1 transparent GIF (open tracking)
  GET /click/<token>         → redirect + record click
  GET /convert/<token>       → record conversion
  GET /api/events            → all tracking records as JSON
  GET /api/stats             → aggregate stats as JSON

Run:
    python tracker/tracking_server.py
"""

import json
import os
import threading
from datetime import datetime
from urllib.parse import unquote

from flask import Flask, Response, jsonify, redirect, request

# ── Paths ──────────────────────────────────────────────────────────────────────
DATA_DIR     = os.path.join(os.path.dirname(__file__), "..", "data")
TRACKER_FILE = os.path.join(DATA_DIR, "email_tracker.json")

app = Flask(__name__)


# ══════════════════════════════════════════════════════════════════════════════
# WINDOWS DESKTOP NOTIFICATION
# ══════════════════════════════════════════════════════════════════════════════

def _notify(title: str, message: str):
    """
    Fire a Windows 10/11 toast notification in a background thread.
    Tries win10toast first, then plyer, then terminal print as fallback.
    """
    def _run():
        try:
            from win10toast import ToastNotifier
            toaster = ToastNotifier()
            toaster.show_toast(
                title,
                message,
                icon_path = None,
                duration  = 7,
                threaded  = True,
            )
        except Exception:
            try:
                from plyer import notification
                notification.notify(
                    title    = title,
                    message  = message,
                    app_name = "SuperBFSI Tracker",
                    timeout  = 7,
                )
            except Exception:
                print(f"\n{'='*55}")
                print(f"  🔔  {title}")
                print(f"  {message}")
                print(f"{'='*55}\n")

    threading.Thread(target=_run, daemon=True).start()


def _campaign_rates(all_data: list) -> str:
    """Return a one-line campaign summary for the notification body."""
    total   = len(all_data)
    if total == 0:
        return ""
    opened  = sum(1 for r in all_data if r.get("opened"))
    clicked = sum(1 for r in all_data if r.get("clicked"))
    conv    = sum(1 for r in all_data if r.get("converted"))
    return (
        f"Campaign → "
        f"Open: {round(opened/total*100,1)}%  "
        f"Click: {round(clicked/total*100,1)}%  "
        f"Conv: {round(conv/total*100,1)}%"
    )


# ══════════════════════════════════════════════════════════════════════════════
# DATA HELPERS
# ══════════════════════════════════════════════════════════════════════════════

def _load() -> list:
    if os.path.exists(TRACKER_FILE):
        with open(TRACKER_FILE, "r") as f:
            return json.load(f)
    return []


def _save(data: list):
    os.makedirs(DATA_DIR, exist_ok=True)
    with open(TRACKER_FILE, "w") as f:
        json.dump(data, f, indent=2)


def _find(data: list, token: str):
    for r in data:
        if r.get("tracking_token") == token:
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
# ROUTES
# ══════════════════════════════════════════════════════════════════════════════

@app.route("/pixel/<token>.gif")
def tracking_pixel(token: str):
    """Serve tracking pixel + fire OPEN notification."""
    data   = _load()
    record = _find(data, token)

    if record and not record.get("opened"):
        record["opened"]    = True
        record["opened_at"] = datetime.now().isoformat()
        record["status"]    = "opened"
        _save(data)

        name    = record.get("customer_name", "Someone")
        product = record.get("product", "")
        score   = record.get("conversion_score", 0)

        print(f"📬 OPENED  → {name} <{record.get('email')}>")

        # ── Windows desktop notification ──────────────────────────────────
        _notify(
            title   = f"📬 Email Opened — {name}",
            message = (
                f"Product: {product}  |  Score: {score}\n"
                f"{_campaign_rates(data)}"
            ),
        )

    return Response(
        _make_1x1_gif(),
        mimetype = "image/gif",
        headers  = {
            "Cache-Control": "no-store, no-cache, must-revalidate, max-age=0",
            "Pragma":        "no-cache",
            "Expires":       "0",
        },
    )


@app.route("/click/<token>")
def track_click(token: str):
    """Record click + fire CLICK notification + redirect customer."""
    destination = unquote(request.args.get("url", "https://www.google.com"))

    data   = _load()
    record = _find(data, token)

    if record:
        if not record.get("opened"):
            record["opened"]    = True
            record["opened_at"] = datetime.now().isoformat()
            record["status"]    = "opened"

        if not record.get("clicked"):
            record["clicked"]    = True
            record["clicked_at"] = datetime.now().isoformat()
            record["status"]     = "clicked"
            _save(data)

            name    = record.get("customer_name", "Someone")
            product = record.get("product", "")
            score   = record.get("conversion_score", 0)

            print(f"🖱️  CLICKED → {name} <{record.get('email')}>")

            # ── Windows desktop notification ──────────────────────────────
            _notify(
                title   = f"🖱️ Link Clicked — {name}",
                message = (
                    f"Product: {product}  |  Score: {score}\n"
                    f"{_campaign_rates(data)}"
                ),
            )
        else:
            _save(data)

    return redirect(destination, code=302)


@app.route("/convert/<token>")
def track_conversion(token: str):
    """Record conversion + fire CONVERSION notification."""
    data   = _load()
    record = _find(data, token)

    if record:
        if not record.get("clicked"):
            record["clicked"]    = True
            record["clicked_at"] = datetime.now().isoformat()
        record["converted"]    = True
        record["converted_at"] = datetime.now().isoformat()
        record["status"]       = "converted"
        _save(data)

        name    = record.get("customer_name", "Someone")
        product = record.get("product", "")
        score   = record.get("conversion_score", 0)

        print(f"✅ CONVERTED → {name} <{record.get('email')}>")

        # ── Windows desktop notification ──────────────────────────────────
        _notify(
            title   = f"✅ CONVERTED — {name}!",
            message = (
                f"Product: {product}  |  Score: {score}\n"
                f"{_campaign_rates(data)}"
            ),
        )

    return jsonify({"status": "ok"})


@app.route("/api/events")
def api_events():
    return jsonify(_load())


@app.route("/api/stats")
def api_stats():
    data  = _load()
    total = len(data)
    if total == 0:
        return jsonify({
            "total_sent": 0, "total_opened": 0,
            "total_clicked": 0, "total_converted": 0,
            "open_rate": 0, "click_rate": 0, "conversion_rate": 0,
        })
    opened    = sum(1 for r in data if r.get("opened"))
    clicked   = sum(1 for r in data if r.get("clicked"))
    converted = sum(1 for r in data if r.get("converted"))
    return jsonify({
        "total_sent":      total,
        "total_opened":    opened,
        "total_clicked":   clicked,
        "total_converted": converted,
        "open_rate":       round(opened    / total * 100, 1),
        "click_rate":      round(clicked   / total * 100, 1),
        "conversion_rate": round(converted / total * 100, 1),
    })


@app.route("/health")
def health():
    return jsonify({"status": "ok", "server": "SuperBFSI Tracking Server"})


# ══════════════════════════════════════════════════════════════════════════════
# MAIN
# ══════════════════════════════════════════════════════════════════════════════



# ══════════════════════════════════════════════════════════════════════════════
# EXPLICIT FEEDBACK ROUTES  (Stage 4 — Feedback Loop)
# ══════════════════════════════════════════════════════════════════════════════

@app.route("/feedback/<token>/<signal>")
def record_feedback(token: str, signal: str):
    """
    Customer clicks a feedback link in the email.
    Signal: helpful | not_useful | unsubscribe

    Returns a simple thank-you HTML page (no redirect needed).
    """
    VALID_SIGNALS = {"helpful", "not_useful", "unsubscribe"}
    if signal not in VALID_SIGNALS:
        return jsonify({"error": "Invalid signal"}), 400

    data   = _load()
    record = _find(data, token)

    if record:
        # Store feedback signal on the tracker record
        record[f"feedback_{signal}"] = True
        record[f"feedback_{signal}_at"] = datetime.now().isoformat()
        if signal == "unsubscribe":
            record["unsubscribed"] = True
            record["status"]       = "unsubscribed"
        _save(data)

        # Also write to feedback store
        try:
            import sys, os
            sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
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
            print(f"⚠️  Could not write to feedback store: {e}")

        name = record.get("customer_name", "there")

        # Desktop notification
        msg_map = {
            "helpful":     f"👍 {name} found the email helpful!",
            "not_useful":  f"👎 {name} said email was not useful",
            "unsubscribe": f"🚫 {name} unsubscribed",
        }
        _notify(f"💬 Feedback — {name}", msg_map.get(signal, signal))
        print(f"💬 FEEDBACK [{signal}] → {name} <{record.get('email')}>")

    # Return a clean thank-you page
    pages = {
        "helpful": (
            "<h2 style='font-family:Arial;color:#2e7d32;text-align:center;margin-top:80px'>"
            "Thank you for your feedback! 😊</h2>"
            "<p style='font-family:Arial;text-align:center;color:#555'>"
            "We're glad you found this useful. We'll keep improving.</p>"
        ),
        "not_useful": (
            "<h2 style='font-family:Arial;color:#e65100;text-align:center;margin-top:80px'>"
            "Thanks for letting us know 🙏</h2>"
            "<p style='font-family:Arial;text-align:center;color:#555'>"
            "We'll use your feedback to send you more relevant emails.</p>"
        ),
        "unsubscribe": (
            "<h2 style='font-family:Arial;color:#555;text-align:center;margin-top:80px'>"
            "You've been unsubscribed ✓</h2>"
            "<p style='font-family:Arial;text-align:center;color:#888'>"
            "You will no longer receive marketing emails from us.</p>"
        ),
    }
    return pages.get(signal, "<p>Feedback recorded. Thank you.</p>")


if __name__ == "__main__":
    port = int(os.environ.get("TRACKING_PORT", 5001))
    print(f"\n{'='*55}")
    print(f"  🚀  SuperBFSI Real-Time Tracking Server")
    print(f"{'='*55}")
    print(f"  Running on   : http://localhost:{port}")
    print(f"  Pixel URL    : http://localhost:{port}/pixel/TOKEN.gif")
    print(f"  Click URL    : http://localhost:{port}/click/TOKEN?url=DEST")
    print(f"  Stats API    : http://localhost:{port}/api/stats")
    print(f"{'='*55}")
    print(f"  🔔  Desktop notifications: ACTIVE")
    print(f"      You will get a Windows popup the moment")
    print(f"      any customer opens or clicks their email.")
    print(f"{'='*55}\n")
    app.run(host="0.0.0.0", port=port, debug=False)
