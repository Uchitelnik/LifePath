# LifePath 🎯 — a savings planner that teens actually trust

**LifePath** helps 14–18-year-olds save up for a concrete dream purchase —
headphones, a monitor, a bike, a laptop. Upload a product screenshot (and
optionally receipt photos), and LifePath turns it into an honest,
week-by-week savings plan with sliders and "what if something breaks"
stress tests.

## Why it is different

- **AI only reads, Python calculates.** The vision model (`qwen/qwen3.8-27b`
  via Groq) extracts the goal price, income and expenses from screenshots and
  free text — but every number on the chart comes from our own deterministic,
  unit-tested calculator. Same inputs → same answer, every time.
- **Plan A vs Plan B.** A dashed line shows the current pace; a bright solid
  line shows what happens when you move the "fewer snacks / cancel a
  subscription / small side job" sliders or enable a force-majeure
  ("headphones broke, −$40 on week 3").
- **Teen safety first.** Nickname-only accounts (no email, no personal data),
  passwords hashed with `werkzeug`, and guardrails in BOTH the system prompt
  and Python code: the AI never suggests loans, crypto, trading, skipping
  meals or dangerous work — and politely refuses such requests.
- **It does not crash.** If the AI service is down, you get a calm yellow
  banner and keep editing numbers manually. A cat photo instead of a product?
  A clear red hint, your plan stays intact. Per-user rate limit
  (10 AI requests / 10 minutes) protects the API key.

## Quick start (4 commands)

```bash
git clone https://github.com/Uchitelnik/LifePath.git
cd LifePath
python -m venv .venv && .venv\Scripts\pip install -r requirements.txt   # Windows
# source .venv/bin/activate && pip install -r requirements.txt          # Linux/macOS

# put your Groq key into .env (see .env.example):
#   GROQ_API_KEY=gsk_...
#   SECRET_KEY=<any long random string>

.venv\Scripts\python app.py       # -> http://127.0.0.1:5000
```

The SQLite database (`lifepath.db`) is created automatically on first run.

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.12 + Flask |
| Database | SQLite (one file, created on the fly) |
| AI | `qwen/qwen3.8-27b` via the official `groq` SDK (vision, `temperature=0`, strict JSON validated with `pydantic`, exactly one retry on broken JSON) |
| Math | Pure deterministic Python (`calculator.py`) — no AI in the numbers |
| Frontend | HTML + CSS + vanilla JS, Chart.js (vendored locally in `static/vendor/`) |

## Project structure

```
app.py               # Flask server: auth, JSON API (parse / simulate / plans)
calculator.py       # Deterministic weekly savings engine (156-week horizon)
ai_helper.py        # Groq vision client + Pydantic schema + teen guardrails
database.py         # SQLite: users (hashed passwords) + saved plans
static/             # style.css, app.js, ui.js, auth.js, vendored Chart.js
templates/          # base, login, register, dashboard
tests/              # unit suites + judge evidence (see below)
.env / .env.example # secrets template (real .env is git-ignored)
```

## Tests

```bash
.venv\Scripts\python tests\test_calculator.py   # 13/13 — savings engine
.venv\Scripts\python tests\test_ai_helper.py    # 28/28 — schema, guardrails, error kinds (offline)
.venv\Scripts\python tests\test_app.py         #  4/4 — rate limiter
.venv\Scripts\python tests\r2_cases.py          #  4/4 — the 4 mandatory judge cases (R2)
.venv\Scripts\python tests\test_vision_live.py  # live vision check (needs GROQ_API_KEY)
```

## Evidence pack for judges

Open `tests/evidence/index.html` — every judging criterion maps to an artifact:

- **R2** — 4 mandatory calculator tests with trajectories:
  `tests/evidence/r2_calculator_tests.html`
- **R3** — two graceful failures (real Groq outage + budget deficit):
  `tests/evidence/r3_failure_1_groq_api.jpeg`, `r3_failure_2_budget_deficit.jpeg`
- **A2** — raw LLM vs LifePath on 10 cases (3/10 vs **10/10**):
  `tests/evidence/a2_llm_vs_lifepath.html`
- **A3** — accuracy over 20 examples (extraction, images, guardrail provocations)
  + honest model limitations: `tests/evidence/a3_accuracy.html`
  (resumable script: `tests/a3_accuracy.py` caches per-case results)
- **A4** — 3 real cases where AI-written code was caught by human-run tests:
  `tests/evidence/a4_found_bugs.md`

Reproduce the A2/A3 experiments yourself — they are plain scripts that call
the same public API. Note: the free Groq tier caps this model at roughly
25–30 requests/day, so heavy runs may need to be resumed the next day
(the A3 script does this automatically).

## AI Disclosures

- **Model working inside the site:** `qwen/qwen3.8-27b` served by Groq —
  chosen for vision + strict-JSON support + speed; answers are validated
  with Pydantic and post-filtered by code-side guardrails.
- **AI coding assistant:** an LLM helped write code under human direction,
  one small step at a time. Every step was tested by a human; three real
  AI-introduced bugs were caught by tests and fixed — documented with
  before/after in `tests/evidence/a4_found_bugs.md` (judging criterion A4).
- The calculator, the guardrail patterns, the rate limiter and all judge
  evidence scripts are plain deterministic Python reviewed and tested by
  the human author.

## Security

- No email / phone / real name is ever requested.
- Passwords are stored only as `werkzeug.security` hashes.
- The API key lives in `.env`, which is **git-ignored** — check the repo:
  no key ever gets committed.

---

Made for the **Global AI Builder's Challenge**. Demo: register a nickname,
paste *"I already have $50 saved. I earn $30 a week and spend $8 on snacks.
I want headphones for $120."* — and watch the plan build itself.
