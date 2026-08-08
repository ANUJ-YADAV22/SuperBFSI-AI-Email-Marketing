# SuperBFSI — AI-Powered Email Marketing Automation

![CI](https://github.com/REPLACE_WITH_YOUR_USERNAME/superbfsi-ai-email-marketing/actions/workflows/ci.yml/badge.svg)

An end-to-end, multi-agent marketing automation platform built for a fictional
Banking, Financial Services & Insurance (BFSI) company. It predicts customer
behaviour with a trained ML model, generates a genuinely unique, personalised
email per customer with a local LLM, sends it through Gmail, and tracks opens,
clicks, and conversions live on a real-time dashboard.

Built as a progressive engineering project — three stages, each adding a new
layer of intelligence on top of the last (segment-level campaigns →
per-customer hyper-personalisation → real-time tracking with a feedback loop).

## Try it in 60 seconds (no Gmail, no Ollama)

```bash
git clone <this-repo>
cd superbfsi-ai-email-marketing
pip install -r requirements.txt
cp .env.example .env          # DEMO_MODE=true is already set
streamlit run app.py
```

`DEMO_MODE=true` swaps the local LLM and Gmail SMTP for realistic canned
responses, so the entire pipeline — segmentation, personalisation, sending,
live tracking dashboard — runs immediately with zero external accounts or
GPU. Flip it to `false` any time to use real Ollama inference and real Gmail
delivery.

---

## Why this project

This repo is meant to demonstrate practical, end-to-end system design rather
than a single notebook or script:

- **ML in production, not just training** — a Random Forest model's output
  (best product, tone, send time, conversion score) directly drives
  application logic (send order, personalisation).
- **Multi-agent orchestration** — research, strategy, copywriting, and QA are
  split into separate composable agent functions, chained together instead of
  one monolithic prompt.
- **Real-time systems** — Server-Sent Events push open/click/conversion
  events to a live dashboard with no polling or page refresh.
- **A closed feedback loop** — engagement outcomes are logged and used to
  retrain the behaviour model, instead of a one-shot batch prediction.
- **Operational correctness** — background scheduling had to be moved out of
  Streamlit's request-response lifecycle into a standalone process to survive
  reruns; see the debugging notes in `PROJECT_CONTEXT.md`.

---

## Architecture

```
                       ┌─────────────────────┐
   customers.csv/json →│   ML Behaviour Model │→ product / tone / time / score
                       │ (Random Forest, per  │   per customer
                       │  customer prediction)│
                       └──────────┬───────────┘
                                  │ sorted by conversion score
                                  ▼
                    ┌─────────────────────────────┐
                    │        Agent Pipeline        │
                    │ Research → Strategy → Copy   │
                    │            → QA              │
                    └──────────────┬───────────────┘
                                   │ unique HTML email + tracking pixel/CTA
                                   ▼
                    ┌─────────────────────────────┐
                    │   Gmail SMTP (email_sender)  │
                    └──────────────┬───────────────┘
                                   │
                                   ▼
     Customer opens/clicks  →  Flask tracking server  →  SSE broadcast
                                   │                          │
                                   ▼                          ▼
                        email_tracker.json           Live dashboard (/dashboard)
                                   │
                                   ▼
                      feedback/ retraining loop → updates behaviour_model.pkl
```

**Two processes, by design:** `server.py` runs the scheduler, tracking
endpoints, and SSE stream in a standalone process so it survives Streamlit's
per-interaction reruns. `app.py` is the Streamlit UI and talks to it over
HTTP instead of running its own background thread.

---

## Features

- CSV/JSON customer ingestion with validation
- Random Forest model predicting per-customer product fit, tone, send time,
  and a conversion score used to prioritise send order
- KMeans segmentation mode for segment-level campaigns (Stage 2)
- Per-customer hyper-personalised email generation via a local LLM (Ollama)
- Sequential agent pipeline: research → strategy → copywriting → QA, each
  step a focused LLM call feeding the next
- Gmail SMTP delivery with an embedded tracking pixel and tracked CTA link
- Flask tracking server: open/click/conversion events over Server-Sent Events
- Live Streamlit + HTML dashboards: funnel, breakdown by product/tone/time,
  top converters, event feed
- Feedback store + retrainer that folds engagement outcomes back into the ML
  model
- **LLM eval & observability layer** — every generated email is scored
  against the writing contract the prompt asks for (word count, banned
  words, required CTA/sign-off, personalisation), every LLM call is timed
  per pipeline stage, and a golden set of fixed customer profiles gives a
  repeatable regression check — see [LLM Eval & Observability](#llm-eval--observability)

---

## Tech Stack

| Layer | Technology |
|---|---|
| UI | Streamlit |
| LLM | Ollama (LLaMA 3.2), local inference |
| ML | scikit-learn (Random Forest, KMeans) |
| Email delivery | Gmail SMTP (`smtplib`) |
| Real-time tracking | Flask + Server-Sent Events |
| Data storage | JSON files (no DB required at this scale) |
| Config | `python-dotenv` |
| Data processing | pandas, numpy |

---

## Project Structure

```
├── app.py                    # Streamlit UI (multi-mode)
├── server.py                 # Standalone scheduler + tracking + SSE server
├── main.py                   # CLI bulk-campaign runner
├── email_sender.py           # Gmail SMTP + HTML email builder + tracking embed
├── data_loader.py            # Customer data loading/validation
├── agents/                   # segmentation, per-segment email generation, per-customer personalisation
├── models/                   # Random Forest training + inference + evaluate_model.py
├── tracker/                  # Flask tracking server + dashboards
├── scheduler/                # Background send scheduler
├── feedback/                 # Feedback store + model retraining loop
├── evaluation/                # LLM eval rubric, LLM-as-judge, trace/score stores + dashboard
├── data/                     # Sample data, training set, golden set, generated artifacts
├── tests/                    # pytest suite (45 tests)
├── .github/workflows/ci.yml  # CI: tests + import check, Python 3.11 & 3.12
├── customers.json / .csv     # Synthetic sample customers (safe demo data)
├── Dockerfile / docker-compose.yml
├── requirements.txt
├── pytest.ini
├── .env.example
└── PROJECT_CONTEXT.md        # Detailed internal design log & decisions
```

---

## Getting Started

The 60-second quick start above uses `DEMO_MODE=true`. For real LLM inference
and real email delivery:

### 1. Install dependencies
```bash
pip install -r requirements.txt
```

### 2. Pull the local LLM
```bash
ollama pull llama3.2
ollama serve
```

### 3. Configure credentials
```bash
cp .env.example .env
# set DEMO_MODE=false
# add a Gmail address + App Password (myaccount.google.com → Security → App Passwords)
```

### 4. Train the behaviour model (first run only)
```bash
python data/generate_training_data.py
python models/train_model.py
```

### 5. Run it
```bash
# Terminal 1 — backend: scheduler, tracking, SSE
python server.py

# Terminal 2 — UI
streamlit run app.py
```

Then open:
- Streamlit UI → `http://localhost:8501`
- Live tracking dashboard → `http://localhost:5001/dashboard`

For real (non-localhost) open/click tracking, expose the tracking server with
a tunnel (e.g. `ngrok http 5001`) and set `TRACKING_SERVER_URL` accordingly.

### Or with Docker
```bash
cp .env.example .env
docker compose up
```
Source is bind-mounted into both containers, so code edits are picked up
without rebuilding the image — only `requirements.txt` changes need a rebuild
(`docker compose up --build`).

---

## Testing & CI

```bash
pip install pytest
pytest
```

45 tests cover the parts of the system that are easiest to silently break —
CSV/JSON loading and validation, both segmentation paths (rule-based and
KMeans), the ML predictor's output contract, the tracking store's event
state machine (sent → opened → clicked → converted), the feedback store's
signal recording, the demo-mode fallbacks, and the LLM eval rubric
(including a golden-set regression check on real email generation). GitHub Actions
(`.github/workflows/ci.yml`) runs the suite plus an import-sanity check
against Python 3.11 and 3.12 on every push.

One of these tests caught a real bug during development: `sync_from_tracker`
in `feedback/feedback_store.py` passed `source` as both a dict-unpacked
argument and an explicit keyword, which raised a `TypeError` the moment a
customer actually converted. Fixed and now regression-tested.

---

## Model Evaluation

```bash
python models/evaluate_model.py
```

Generates [`models/EVALUATION.md`](./models/EVALUATION.md): held-out test
accuracy, per-class precision/recall, and feature importances for each of
the three prediction targets. The importances are the more interesting part
— they're not just accuracy numbers, they show *why* the model predicts what
it does:

| Target | Top driver | Accuracy (20% holdout) |
|---|---|---|
| Best product | Income (43%), then age (39%) | 99.0% |
| Best tone | Recency of last interaction (58%), engagement (33%) | 99.5% |
| Best send time | Age (87%) | 100.0% |

That pattern (income/age → product fit, recency/engagement → tone, age →
timing) matches domain intuition about BFSI customers, which is a useful
sanity check that the model learned a sensible signal rather than an
artifact of the synthetic data generator.

---

## LLM Eval & Observability

Most of this codebase is fairly typical "ML in production" engineering. The
harder, less-templated question is: **once an LLM is writing the actual
customer-facing output, how do you know it's still writing it well?** A
prompt tweak, a model swap (`OLLAMA_MODEL` in `utils/llm.py`), or the model
just having an off day can silently degrade output quality with nothing in
the logs to show it. `evaluation/` exists to close that gap.

**Two signals, logged on every generation:**

- **Deterministic rubric** (`evaluation/rubric.py`) — `agents/personalisation_agent.py`
  asks the LLM to follow ten explicit writing rules (opens with a specific
  greeting, mentions the customer's city early, includes exactly one
  concrete number, avoids spam-trigger words, signs off a specific way,
  stays within a word count, and more). The rubric re-checks the model's
  *actual output* against that same contract with plain string/regex logic
  — no LLM call, no network, so it's fast and deterministic enough to run
  in CI on every push. Each rule is scored independently, so a dip in the
  overall score is traceable to exactly which rule broke.
- **LLM-as-judge** (`evaluation/llm_judge.py`, real mode only) — a second,
  constrained model call scores the email on qualities the rubric can't
  check mechanically: does the tone genuinely match "Urgent" vs.
  "Professional", is the personalisation specific or generic filler, is the
  case for acting now actually persuasive. Skipped in `DEMO_MODE`, since
  judging a fixed canned string is theater, not evaluation.

**Observability:** every call to `query_ollama()` is timed and tagged with
which pipeline stage made it (`personalisation`, `segment_email`, `qa`,
`llm_judge`), logged to `data/llm_traces.json`. The dashboard surfaces
average/p95 latency per stage — useful for spotting, e.g., that the QA pass
is the slow step, not generation.

**Golden set regression check:** `data/golden_customers.json` is a fixed
set of five diverse customer profiles. `tests/test_eval_harness.py` runs
generation against all five in CI (via `DEMO_MODE`, so it's fast and
deterministic) and asserts scores stay above a floor — the same idea as a
snapshot test, applied to LLM output instead of code. The dashboard has a
"Run golden set now" button that does the same thing interactively against
whatever mode is currently configured, so a prompt change can be
sanity-checked in seconds instead of waiting for a real campaign to reveal
a regression.

View it live in the app under **🧪 Eval & Observability** — score trend over
time, per-rule pass rates, per-stage latency, and the golden-set runner.

```bash
pytest tests/test_eval_harness.py -v
```

---

## Key Engineering Decisions

- **Random Forest over a neural net** — small tabular dataset, needs
  probability scores for ranking, trains in seconds, no GPU required.
- **Local LLM (Ollama) over a hosted API** — zero inference cost, no
  internet dependency, and customer financial data never leaves the machine.
- **JSON files over a database** — the data volume here (hundreds of
  customers, not millions) doesn't justify Postgres/SQLite overhead; JSON is
  easy to inspect and version during development.
- **Standalone tracking server over an in-Streamlit thread** — Streamlit
  kills background threads on every rerun, so scheduling and SSE broadcasting
  live in `server.py`, a separate long-running process.

More detail and the full stage-by-stage build history is in
[`PROJECT_CONTEXT.md`](./PROJECT_CONTEXT.md).

---

## Skills Demonstrated

A few concrete things this project exercises, in case you're reading this
as a reviewer (or you're me, prepping to talk about it in an interview):

- **Applied ML, not just `model.fit()`** — feature engineering from raw
  customer fields, a real 80/20 held-out evaluation (not just training
  accuracy), and feature-importance analysis to explain *why* the model
  predicts what it does (see [Model Evaluation](#model-evaluation)).
- **Debugging under test** — writing the test suite surfaced a real crash
  bug in the feedback pipeline (duplicate keyword argument) that only fired
  on the "customer converts" path. Found it, fixed it, regression-tested it.
- **Distinguishing working code from cruft** — a full audit removed an
  orphaned, broken CrewAI scaffold (dead imports, functions that referenced
  modules that didn't exist) that had nothing to do with what the app
  actually runs. Recognizing dead code and being willing to delete it is as
  important as writing new code.
- **Operational thinking, not just "it works on my machine"** — the tracking
  server had to be pulled out of the Streamlit process because Streamlit
  kills background threads on every rerun; that's a state-management bug
  you only find by actually running the thing continuously, not by reading
  the code.
- **Making a demo actually demoable** — `DEMO_MODE` exists because the
  difference between "runs on my laptop with my Ollama install" and "a
  recruiter can clone this and see it work in 60 seconds" matters.
- **Security hygiene** — real Gmail credentials and real personal data were
  in this repo before a pre-publish audit; recognizing that and fixing it
  before the first `git push` is a habit, not a one-time favor.
- **LLM evaluation, not just "the demo looked fine"** — a deterministic
  rubric that checks the model's output against the same rules the prompt
  asked for, a golden-set regression test that runs in CI, and per-stage
  latency tracking — the difference between "I called an LLM" and "I can
  tell you whether the LLM is still doing its job" (see
  [LLM Eval & Observability](#llm-eval--observability)).

---

## Security note

`.env` is git-ignored — never commit real credentials. Use `.env.example` as
the template. Sample customer data in this repo is synthetic; if you point
this at real customers, keep that data out of version control as well.

---

## License

MIT — see [LICENSE](./LICENSE).
