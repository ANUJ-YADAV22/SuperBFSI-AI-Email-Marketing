"""
scheduler/email_scheduler.py  –  FIXED
========================================
Key fixes vs original:
  1. SCHEDULE_IMMEDIATELY=true sends in ~10s (default for dev/demo)
  2. Stale queued items get rescheduled on startup instead of stuck forever
  3. Scheduler checks every 10s instead of 30s
  4. send_fn return value handling works with both (str,str) and bool returns
"""

import json
import os
import threading
import time
from datetime import datetime, timedelta
from typing import Callable

from dotenv import load_dotenv
load_dotenv()

DATA_DIR   = os.path.join(os.path.dirname(__file__), "..", "data")
QUEUE_FILE = os.path.join(DATA_DIR, "email_queue.json")

# true = send in 10s (great for testing). false = use 6AM/12PM/7PM windows
SCHEDULE_IMMEDIATELY = os.getenv("SCHEDULE_IMMEDIATELY", "true").lower() == "true"

SEND_WINDOWS = {
    "Morning":   {"hour": 6,  "minute": 0},
    "Afternoon": {"hour": 12, "minute": 0},
    "Evening":   {"hour": 19, "minute": 0},
}


def get_next_send_time(best_time: str) -> datetime:
    if SCHEDULE_IMMEDIATELY:
        return datetime.now() + timedelta(seconds=10)
    window    = SEND_WINDOWS.get(best_time, SEND_WINDOWS["Morning"])
    now       = datetime.now()
    scheduled = now.replace(hour=window["hour"], minute=window["minute"], second=0, microsecond=0)
    if scheduled <= now:
        scheduled += timedelta(days=1)
    return scheduled


class EmailQueue:
    def __init__(self):
        self._lock = threading.Lock()
        self._data: list[dict] = []
        self._load()

    def _load(self):
        if os.path.exists(QUEUE_FILE):
            try:
                with open(QUEUE_FILE, "r") as f:
                    self._data = json.load(f)
            except Exception:
                self._data = []
        else:
            self._data = []

    def _save(self):
        os.makedirs(DATA_DIR, exist_ok=True)
        with open(QUEUE_FILE, "w") as f:
            json.dump(self._data, f, indent=2, default=str)

    def add(self, email, customer_name, subject, body, best_time, cta_url,
            product, tone, conversion_score, tracking_token) -> dict:
        scheduled_at = get_next_send_time(best_time)
        item = {
            "id": tracking_token, "email": email, "customer_name": customer_name,
            "subject": subject, "body": body, "cta_url": cta_url,
            "product": product, "tone": tone, "best_time": best_time,
            "conversion_score": conversion_score, "tracking_token": tracking_token,
            "scheduled_at": scheduled_at.isoformat(), "sent_at": None,
            "status": "queued", "error": None,
        }
        with self._lock:
            self._load()
            self._data = [d for d in self._data if d.get("email") != email]
            self._data.append(item)
            self._save()
        return item

    def get_due(self) -> list[dict]:
        now = datetime.now()
        with self._lock:
            self._load()
            return [d for d in self._data
                    if d.get("status") == "queued"
                    and datetime.fromisoformat(d["scheduled_at"]) <= now]

    def mark_sent(self, token: str, status_msg: str = ""):
        with self._lock:
            self._load()
            for item in self._data:
                if item.get("id") == token or item.get("tracking_token") == token:
                    item["status"] = "sent"
                    item["sent_at"] = datetime.now().isoformat()
                    item["error"] = None
                    break
            self._save()

    def mark_failed(self, token: str, error: str):
        with self._lock:
            self._load()
            for item in self._data:
                if item.get("id") == token or item.get("tracking_token") == token:
                    item["status"] = "failed"
                    item["error"] = error
                    break
            self._save()

    def reschedule_stale(self):
        """Fix items stuck in 'queued' with scheduled_at far in the past."""
        with self._lock:
            self._load()
            now = datetime.now()
            changed = False
            for item in self._data:
                if item.get("status") == "queued":
                    try:
                        sched = datetime.fromisoformat(item["scheduled_at"])
                        if sched < now - timedelta(minutes=5):
                            item["scheduled_at"] = (now + timedelta(seconds=10)).isoformat()
                            changed = True
                            print(f"  🔧 Rescheduled stale email for {item.get('customer_name')}")
                    except Exception:
                        pass
            if changed:
                self._save()

    def all_items(self) -> list[dict]:
        with self._lock:
            self._load()
            return list(self._data)

    def clear(self):
        with self._lock:
            self._data = []
            self._save()

    def stats(self) -> dict:
        items = self.all_items()
        return {
            "total":  len(items),
            "queued": sum(1 for i in items if i.get("status") == "queued"),
            "sent":   sum(1 for i in items if i.get("status") == "sent"),
            "failed": sum(1 for i in items if i.get("status") == "failed"),
            "items":  items,
        }


class ScheduledSender:
    def __init__(self, queue: EmailQueue, send_fn: Callable, tracker):
        self.queue    = queue
        self.send_fn  = send_fn
        self.tracker  = tracker
        self._running = False
        self._thread  = None

    def start(self):
        if self._running:
            return
        self.queue.reschedule_stale()
        self._running = True
        self._thread  = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()
        print("⏰ Email scheduler started (checking every 10s)")

    def stop(self):
        self._running = False

    def _loop(self):
        while self._running:
            try:
                self._process_due()
            except Exception as e:
                print(f"⚠️ Scheduler error: {e}")
            time.sleep(10)

    def _process_due(self):
        due_items = self.queue.get_due()
        if not due_items:
            return
        print(f"\n⏰ Scheduler: {len(due_items)} email(s) due")
        for item in due_items:
            name  = item["customer_name"]
            email = item["email"]
            token = item["tracking_token"]
            print(f"  📧 Sending to {name} <{email}>")
            try:
                result = self.send_fn(
                    receiver_email=email, subject=item["subject"],
                    body=item["body"], tracking_token=token,
                    cta_url=item.get("cta_url", "https://superbfsi.com"),
                )
                # Handle both (str, str) tuple and (bool, str) tuple
                if isinstance(result, tuple):
                    first = result[0]
                    ok = (first is True) or (isinstance(first, str) and ("✅" in first or first.lower().startswith("sent")))
                    msg = str(result[1] if len(result) > 1 else first)
                else:
                    ok = bool(result)
                    msg = str(result)

                if ok:
                    self.queue.mark_sent(token, msg)
                    self.tracker.record_sent(
                        email=email, customer_name=name,
                        product=item.get("product", ""), tone=item.get("tone", ""),
                        send_time=item.get("best_time", ""),
                        conversion_score=item.get("conversion_score", 0),
                        tracking_token=token,
                    )
                    print(f"  ✅ Sent → {name}")
                else:
                    self.queue.mark_failed(token, msg)
                    print(f"  ❌ Failed → {name}: {msg}")
            except Exception as e:
                self.queue.mark_failed(token, str(e))
                print(f"  ❌ Error → {name}: {e}")


_queue:  EmailQueue      | None = None
_sender: ScheduledSender | None = None


def get_queue() -> EmailQueue:
    global _queue
    if _queue is None:
        _queue = EmailQueue()
    return _queue


def get_sender(send_fn=None, tracker=None) -> "ScheduledSender | None":
    global _sender
    if _sender is None and send_fn and tracker:
        _sender = ScheduledSender(get_queue(), send_fn, tracker)
        _sender.start()
    return _sender
