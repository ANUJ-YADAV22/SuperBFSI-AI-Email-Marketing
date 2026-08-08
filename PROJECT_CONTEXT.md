# SuperBFSI AI Email Marketing — PROJECT CONTEXT

> Single source of truth for the entire project.
> Last updated: Stage 3 (Complete)

---

## Project Summary

An end-to-end AI-powered email marketing system built for a BFSI (Banking, Financial Services & Insurance) company called **SuperBFSI**.

The system takes a list of real customers, predicts individual behaviour using a machine learning model, generates a completely unique personalised email for every single customer using a local LLM (Ollama + LLaMA3), sends it via Gmail SMTP, and tracks opens and clicks in real time with Windows desktop notifications.

Built in 3 progressive stages — each stage added a new layer of intelligence on top of the previous one.

---

## What the System Does (End to End)

```
Upload customers CSV/JSON
        ↓
ML model predicts per customer:
  best product / best tone / best send time / conversion score
        ↓
Customers sorted by conversion score (highest priority first)
        ↓
For each customer:
  → Unique personalised prompt built with name, city,
    age, income, life stage, purchase history, tone
  → Ollama (LLaMA3) generates a 100% unique email
  → Tracking pixel + tracked CTA button embedded in HTML
  → Sent via Gmail SMTP
  → Tracking token stored in email_tracker.json
        ↓
Customer opens email on their phone
  → Pixel loads → Serveo tunnel → Flask server
  → Open recorded + Windows desktop notification fires instantly
        ↓
Customer clicks the CTA button
  → Click recorded + Windows notification fires instantly
  → Customer redirected to product page
        ↓
Conversion Dashboard shows live stats
  → Auto-refreshes every 10 seconds
  → Funnel, breakdowns by product/tone/time, event feed
```

---

## Tech Stack

| Layer | Technology | Purpose |
|---|---|---|
| **UI** | Streamlit | Web app interface, 4 modes |
| **LLM** | Ollama + LLaMA3.2 | Local AI email generation |
| **ML Model** | scikit-learn Random Forest | Behaviour prediction |
| **Email Sending** | Gmail SMTP (smtplib) | Sends HTML emails |
| **Tracking Server** | Flask | Serves pixel, records open/click events |
| **Public Tunnel** | Serveo (SSH) | Exposes localhost to internet |
| **Desktop Alerts** | win10toast + plyer | Windows toast notifications |
| **Data Storage** | JSON files | Lightweight, no database needed |
| **Config** | python-dotenv (.env) | Secure credential management |
| **Data Processing** | pandas, numpy | Customer data handling |

---

## Project Structure

```
AI-EMAIL-MARKETING-STAGE3/
│
├── app.py                          ← Streamlit UI (4 modes)
├── main.py                         ← CLI bulk runner (Stage 2)
├── email_sender.py                 ← Gmail SMTP + HTML builder + tracking embed
├── data_loader.py                  ← JSON/CSV customer loader + validator
│
├── models/
│   ├── behaviour_predictor.py      ← Random Forest ML model (train + predict)
│   └── train_model.py              ← One-time training script
│
├── agents/
│   ├── segmentation_agent.py       ← KMeans clustering (Stage 2)
│   ├── email_agent.py              ← Segment-level email generation + QA (Stage 2)
│   └── personalisation_agent.py    ← Per-customer hyper-personalised email (Stage 3)
│
├── tracker/
│   ├── tracking_server.py          ← Flask server: pixel + click + notifications
│   ├── email_tracker.py            ← Read/write tracking data, analytics
│   └── conversion_dashboard.py     ← Streamlit live dashboard
│
├── utils/
│   ├── llm.py                      ← query_ollama() with error handling
│   └── validator.py                ← Input validation helpers
│
├── data/
│   ├── generate_training_data.py   ← Generates 500 synthetic training samples
│   ├── training_data.csv           ← Labelled training data for ML model
│   ├── behaviour_model.pkl         ← Saved trained model (auto-generated)
│   └── email_tracker.json          ← Live tracking events store
│
├── customers.json                  ← Sample customers (10 records)
├── customers.csv                   ← Same in CSV format
├── real_customers.csv              ← Real customer emails with profiles
├── .env                            ← Credentials (never commit this)
├── requirements.txt
└── PROJECT_CONTEXT.md              ← This file
```

---

## Stages — What Was Built When

### Stage 1 — Foundation
- Single campaign generator (one product, one audience, one email)
- Three prompt agents: Research → Strategy → Copy
- Manual email sending via Gmail SMTP
- Basic Streamlit UI

### Stage 2 — Bulk Campaigns
- Customer data upload (JSON + CSV support)
- KMeans ML segmentation (groups customers into segments)
- One email generated per segment using Ollama
- QA agent checks email before sending
- Bulk send to all customers in each segment
- Streamlit bulk campaign UI with progress bar

### Stage 3 — Hyper-Personalisation + Real-Time Tracking
- Random Forest ML model predicts best product, tone, time and conversion score per individual customer
- Customers ranked and sent to highest conversion score first
- Unique email generated per customer (not per segment)
- HTML emails with embedded tracking pixel and tracked CTA button
- Flask tracking server records opens and clicks in real time
- Serveo SSH tunnel exposes local server to internet for real email tracking
- Windows desktop toast notification fires the moment a customer opens or clicks
- Live Streamlit dashboard with auto-refresh every 10 seconds
- Full analytics: funnel, by product, by tone, by send time, event feed, top converters

---

## Current Status

| Component | Status |
|---|---|
| Stage 1 Single Campaign | ✅ Complete |
| Stage 2 Bulk Campaign | ✅ Complete |
| Stage 3 ML Model | ✅ Complete |
| Stage 3 Personalised Email Generator | ✅ Complete |
| Stage 3 Tracking Server (Flask) | ✅ Complete |
| Stage 3 Open Tracking (Pixel) | ✅ Complete |
| Stage 3 Click Tracking (Redirect) | ✅ Complete |
| Stage 3 Windows Desktop Notifications | ✅ Complete |
| Stage 3 Live Dashboard | ✅ Complete |
| Serveo Public Tunnel | ✅ Working |
| Real Customer CSV (11 emails) | ✅ Ready |
| Gmail SMTP with App Password | ✅ Working |

---

## Key Decisions Made

### 1. Random Forest over Deep Learning for ML model
**Decision:** Use RandomForestClassifier, not a neural network.
**Reason:** The dataset is small tabular data (age, income, engagement etc.). Random Forest handles this better, trains in seconds, gives probability scores for conversion ranking, and needs no GPU. Deep learning would be overkill and slower.

### 2. Local LLM (Ollama) over OpenAI API
**Decision:** Run LLaMA3.2 locally via Ollama instead of calling OpenAI.
**Reason:** Zero API cost, no internet dependency for generation, data stays private (important for financial customer data), and works offline.

### 3. Serveo SSH tunnel over ngrok
**Decision:** Use `ssh -R 80:localhost:5001 serveo.net` instead of ngrok.
**Reason:** ngrok binary kept crashing with `panic: disabled updater should never run` error on the dev machine. Serveo requires zero installation — SSH is already built into Windows 10/11.

### 4. JSON file store over a database
**Decision:** Store all tracking events in `email_tracker.json` instead of SQLite or PostgreSQL.
**Reason:** Simple, no setup, human-readable, sufficient for the scale of this project (hundreds of customers not millions). Easy to download and inspect.

### 5. Gmail App Password over OAuth
**Decision:** Use a 16-character Gmail App Password for SMTP authentication.
**Reason:** OAuth2 for SMTP requires setting up Google Cloud Console, credentials JSON, refresh tokens — far too complex for this stage. App Password is secure enough and takes 2 minutes to set up.

### 6. win10toast + plyer with terminal fallback
**Decision:** Use win10toast as primary, plyer as fallback, terminal print as final fallback for notifications.
**Reason:** win10toast is Windows-native and produces proper toast notifications. If it fails, plyer works cross-platform. Terminal print ensures the developer always sees the event even if both libraries fail.

### 7. One tracking token per customer per campaign
**Decision:** Generate a UUID hex token per customer when the email is sent, embed it in both the pixel URL and click URL.
**Reason:** This links every open and click event to the exact customer record without ambiguity, even if two customers have similar names or emails.

### 8. Conversion score drives send order
**Decision:** Sort customers by conversion score descending before sending.
**Reason:** If the campaign hits a sending limit or time constraint, the highest-value customers are always contacted first. This maximises ROI on partial campaigns.

---

## How to Run (Quick Reference)

### Install dependencies
```bash
pip install -r requirements.txt
```

### Configure credentials in .env
```env
EMAIL_ADDRESS=youremail@gmail.com
EMAIL_PASSWORD=your16charapppassword
TRACKING_SERVER_URL=https://yourserveo.serveo.net
```

### Terminal 1 — Tracking server
```bash
python tracker/tracking_server.py
```

### Terminal 2 — Public tunnel
```bash
ssh -R 80:localhost:5001 serveo.net
```
Copy the `https://xxx.serveo.net` URL → paste into `.env` as `TRACKING_SERVER_URL`

### Terminal 3 — Streamlit app
```bash
streamlit run app.py
```

### First-time model training (automatic on first run, or manual)
```bash
python data/generate_training_data.py
python models/train_model.py
```

---

## Sample / Demo Data

The repo ships with fully synthetic customer records (`customers.json`, `customers.csv`)
so anyone can clone and run a demo campaign immediately, with no real personal data
involved. For live testing, supply your own customer list in the same schema —
never commit real customer PII (names, emails, income) to the repository.

---

## Known Issues & Notes

- Serveo tunnel drops if the SSH terminal is closed. Keep Terminal 2 running during campaigns.
- LLaMA3.2 must be pulled before first run: `ollama pull llama3.2`
- The `.env` file must never be committed to Git. Add it to `.gitignore`.
- `behaviour_model.pkl` is excluded from the zip — it auto-regenerates on first run.

---

## Pre-publish Cleanup Log

Before this repo was published, a full audit was done (every module import-checked,
core pipelines smoke-tested):

- Removed `campaign_manager.py`, `agents/research_agent.py`, `agents/strategy_agent.py`,
  `agents/qa_agent.py`, and `tasks/` — an orphaned, never-imported Stage 1 CrewAI
  scaffold that was superseded by the working pipelines in `app.py`/`main.py`, and
  was broken on import (`agents.copy_agent` didn't exist; `utils.llm` never defined
  the `llm` object it was importing). Nothing in the working app depended on it.
- Removed `crewai` and `langchain-community` from `requirements.txt` since nothing
  remaining imports them.
- Removed duplicate dead files (`app_backup.py`, `app_original.py` — identical to
  each other, superseded by `app.py`) and a stray empty directory.
- Verified all 25 remaining Python modules import cleanly, and smoke-tested
  `data_loader`, `agents/segmentation_agent` (KMeans), and
  `models/behaviour_predictor` (Random Forest inference) against the sample data.

---

## Placement/Portfolio Hardening Pass

- Added `DEMO_MODE` (default `true` in `.env.example`) — `utils/llm.py` and
  `email_sender.py`/`server.py` short-circuit to canned output / simulated
  sends, so the full pipeline runs with zero external setup (no Ollama, no
  Gmail account). Real mode is one env var away.
- Added a 34-test `pytest` suite (`tests/`) covering `data_loader`,
  `segmentation_agent` (rule-based + KMeans), `behaviour_predictor`,
  `email_tracker`, `feedback_store`, `validator`, and the demo-mode paths.
- Writing the feedback-store tests surfaced a real bug:
  `sync_from_tracker()` in `feedback/feedback_store.py` passed `source` both
  via a dict-unpacked `base` and as an explicit keyword when recording a
  `converted` signal, raising `TypeError: got multiple values for keyword
  argument 'source'`. This only fired when a real conversion event was
  synced. Fixed and covered by `test_sync_from_tracker_derives_signals`.
- Added GitHub Actions CI (`.github/workflows/ci.yml`): runs the test suite
  and an import-sanity check on Python 3.11 and 3.12, on every push/PR.
- Added `Dockerfile` + `docker-compose.yml` (bind-mounted source, so code
  edits don't require an image rebuild).
- Added `models/evaluate_model.py`, generating `models/EVALUATION.md` with
  held-out test accuracy, per-class precision/recall, and feature
  importances per prediction target — makes the model's reasoning
  inspectable instead of a black box.

---

## LLM Eval & Observability Layer (Post-Stage-3 Hardening)

**Problem:** the personalisation prompt (`agents/personalisation_agent.py`)
asks the LLM to follow ten explicit writing rules, but nothing ever
verified the LLM actually followed them. A prompt edit, a model swap, or a
bad generation could silently ship a broken email with no signal anywhere
in the system.

**What was added:**
- `evaluation/rubric.py` — deterministic, regex/string-based re-check of
  the model's output against its own writing contract (greeting format,
  word count 100-180, no spam words, exactly one concrete number, has a
  CTA, has the sign-off, subject is personalised, purchase history
  referenced when relevant). No network call — safe to run in CI.
- `evaluation/llm_judge.py` — optional second model call (skipped in
  `DEMO_MODE`) scoring tone match, personalisation depth, and
  persuasiveness — things a regex can't judge.
- `evaluation/eval_store.py` — JSON-list stores for both scores
  (`data/eval_scores.json`) and per-stage LLM call latency
  (`data/llm_traces.json`), following the same load/append convention as
  `tracker/email_tracker.py`. Both are gitignored, regenerated at runtime.
- `utils/llm.query_ollama()` now accepts a `stage` label and times every
  call (demo or real), logging latency + a rough token estimate — this is
  the observability half: which pipeline stage is actually slow.
- `agents/personalisation_agent.generate_personalised_email()` scores and
  logs every generation automatically; failures in eval logging are
  swallowed so they can never break an actual campaign send.
- `data/golden_customers.json` — 5 fixed, diverse customer profiles used
  as a regression fixture.
- `tests/test_eval_harness.py` — 11 tests: rubric unit tests on controlled
  good/bad synthetic emails, eval_store round-trip tests, and an
  end-to-end golden-set test that runs real generation (via `DEMO_MODE`
  for CI speed/determinism) and asserts scores stay above a floor.
- New Streamlit tab **🧪 Eval & Observability** (`evaluation/eval_dashboard.py`):
  score trend chart, per-rule pass-rate bar chart, per-stage latency table,
  and a "Run golden set now" button for interactive regression checking.

**Why this matters for the interview pitch:** it's the difference between
"I built a feature that calls an LLM" and "I built a feature that calls an
LLM and I can prove, on every push, whether it's still doing its job."
