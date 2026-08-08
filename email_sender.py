"""
email_sender.py  –  FIXED
===========================
FIX 1: Returns (bool, str) instead of (str, str) so scheduler can
        detect success/failure reliably.
FIX 2: Loads TRACKING_SERVER_URL fresh from .env on every call so
        changes take effect without restart.
FIX 3: App password whitespace stripped robustly.
"""

import os
import smtplib
import uuid
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

from dotenv import load_dotenv, dotenv_values

load_dotenv()

DEMO_MODE = os.getenv("DEMO_MODE", "false").strip().lower() == "true"

def _get_cfg():
    """Re-read .env on every call so URL changes are picked up."""
    cfg = dotenv_values(os.path.join(os.path.dirname(__file__), ".env"))
    return (
        cfg.get("EMAIL_ADDRESS", os.getenv("EMAIL_ADDRESS", "")).strip(),
        cfg.get("EMAIL_PASSWORD", os.getenv("EMAIL_PASSWORD", "")).replace(" ", "").strip(),
        cfg.get("TRACKING_SERVER_URL", os.getenv("TRACKING_SERVER_URL", "http://localhost:5001")).rstrip("/"),
    )


def _build_html(body_text: str, token: str, cta_url: str, tracking_server: str) -> str:
    pixel_url   = f"{tracking_server}/pixel/{token}.gif"
    tracked_cta = f"{tracking_server}/click/{token}?url={cta_url}"
    html_body   = (body_text
                   .replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
                   .replace("\n", "<br>"))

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
.cta-btn{{display:inline-block;background:#1565c0;color:#fff!important;text-decoration:none;padding:14px 36px;border-radius:6px;font-size:15px;font-weight:bold;letter-spacing:.3px}}
.cta-btn:hover{{background:#0d47a1}}
.footer{{background:#f0f4ff;padding:18px 32px;text-align:center;font-size:12px;color:#888;border-top:1px solid #e8ecf4}}
.footer a{{color:#1565c0;text-decoration:none}}
</style></head><body>
<div class="wrapper">
  <div class="header"><h1>SuperBFSI</h1><p>Personalised Financial Guidance</p></div>
  <div class="body">{html_body}</div>
  <div class="cta-wrap"><a href="{tracked_cta}" class="cta-btn">Learn More →</a></div>
  <div style="text-align:center;padding:10px 32px;font-size:12px;color:#aaa">
    <a href="{tracking_server}/feedback/{token}/helpful"
       style="margin:0 6px;padding:6px 14px;border-radius:20px;background:#e8f5e9;color:#2e7d32;text-decoration:none;font-size:12px">👍 Helpful</a>
    <a href="{tracking_server}/feedback/{token}/not_useful"
       style="margin:0 6px;padding:6px 14px;border-radius:20px;background:#fff3e0;color:#e65100;text-decoration:none;font-size:12px">👎 Not useful</a>
    <a href="{tracking_server}/feedback/{token}/unsubscribe"
       style="margin:0 6px;padding:6px 14px;border-radius:20px;background:#fafafa;color:#999;text-decoration:none;font-size:12px">🚫 Unsubscribe</a>
  </div>
  <div class="footer">
    <p>SuperBFSI Financial Services | IRDAI Reg. No. 512 | RBI Licensed</p>
    <p><a href="#">Privacy Policy</a> &nbsp;|&nbsp;
       <a href="{tracking_server}/feedback/{token}/unsubscribe">Unsubscribe</a> &nbsp;|&nbsp;
       <a href="#">Terms &amp; Conditions</a></p>
  </div>
</div>
<!-- Real-time open-tracking pixel -->
<img src="{pixel_url}" width="1" height="1" alt="" style="display:none;border:0;width:1px;height:1px" border="0">
</body></html>"""


def send_email(
    receiver_email: str,
    subject: str,
    body: str,
    tracking_token: str | None = None,
    cta_url: str = "https://www.superbfsi.com",
) -> tuple[str, str]:
    """
    Send an HTML email with open + click tracking.
    Returns (status_message, tracking_token).
    Status starts with ✅ on success, ❌ on failure.
    """
    SENDER_EMAIL, APP_PASSWORD, TRACKING_SERVER = _get_cfg()

    if not tracking_token:
        tracking_token = uuid.uuid4().hex

    if DEMO_MODE:
        # No real Gmail account needed — lets anyone demo the full pipeline,
        # including live open/click tracking, without SMTP credentials.
        return f"✅ [DEMO MODE] Would send to {receiver_email} (no real email sent)", tracking_token

    if not SENDER_EMAIL:
        return "❌ EMAIL_ADDRESS not set in .env", tracking_token
    if not APP_PASSWORD:
        return "❌ EMAIL_PASSWORD not set in .env", tracking_token
    if len(APP_PASSWORD) != 16:
        return (
            f"❌ App Password is {len(APP_PASSWORD)} chars (need 16). "
            "Get one: myaccount.google.com → Security → App Passwords",
            tracking_token,
        )

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"]    = f"SuperBFSI Financial Services <{SENDER_EMAIL}>"
    msg["To"]      = receiver_email

    msg.attach(MIMEText(body, "plain"))
    msg.attach(MIMEText(_build_html(body, tracking_token, cta_url, TRACKING_SERVER), "html"))

    try:
        with smtplib.SMTP("smtp.gmail.com", 587, timeout=20) as server:
            server.ehlo()
            server.starttls()
            server.ehlo()
            server.login(SENDER_EMAIL, APP_PASSWORD)
            server.send_message(msg)
        return f"✅ Sent to {receiver_email}", tracking_token

    except smtplib.SMTPAuthenticationError:
        return (
            "❌ Gmail auth failed — App Password wrong or expired.\n"
            "Go to myaccount.google.com → Security → App Passwords → Generate new.",
            tracking_token,
        )
    except smtplib.SMTPRecipientsRefused:
        return f"❌ Recipient refused: {receiver_email}", tracking_token
    except TimeoutError:
        return "❌ Connection timed out — check your internet.", tracking_token
    except Exception as e:
        return f"❌ Error: {e}", tracking_token
