# LifePath 🎯 — AI-Assisted Deterministic Savings Planner for Teens (14–18)

> **Global AI Builder's Challenge Submission** · Full rubric evidence (`V1–V3`, `A1–A4`, `R1–R3`, `D1–D4`) with live benchmarks, 45 automated unit tests, real screenshots, and a 2:09 walkthrough video (`promo/lifepath_judge.mp4`).

**LifePath** helps teenagers aged **14–18** save up for a concrete dream purchase — wireless headphones, a bicycle, a monitor, or a laptop. A teen uploads a **product screenshot** plus **1–2 receipt photos** (or types a short sentence about their allowance and spending). The vision model **`qwen/qwen3.8-27b` on Groq** extracts the numbers into strict Pydantic-validated JSON with source tags, while our **deterministic Python calculator** (`calculator.py`, zero AI in the math) simulates the week-by-week trajectory and plots **Plan A (current pace)** against **Plan B (interactive saving sliders + force-majeure stress tests)**.

![LifePath Plan A vs Plan B Dashboard](promo/shots/slider.png)

---

## ⚡ Quick Start (4 Commands)

```bash
git clone https://github.com/Uchitelnik/LifePath.git
cd LifePath
python -m venv .venv && .venv\Scripts\pip install -r requirements.txt   # Windows (use source .venv/bin/activate on Linux/macOS)
# Copy .env.example to .env and set GROQ_API_KEY=gsk_...
.venv\Scripts\python app.py                                             # Opens http://127.0.0.1:5000
```

The SQLite database (`lifepath.db`) is initialized automatically on first launch.

---

## 🧭 Judging Rubric Map (100 / 100 Points)

| Rubric Tag | Max Pts | Section in this README | Primary Artifact in Repo |
|---|:---:|---|---|
| **[V1]** Problem & Audience | 8 | [1. Problem & Teen Audience (`V1`)](#v1-problem--target-audience-1418--8-pts) | Mini-survey & teen scenario below |
| **[V2]** Competitor Comparison | 8 | [2. Honest Comparison (`V2`)](#v2-honest-comparison-with-existing-tools--8-pts) | Table: Mydoh, Bankaroo, Cleo, Google Sheets |
| **[V3]** Practicality & Privacy | 4 | [3. Practicality, Privacy & Rate Limit (`V3`)](#v3-practicality-privacy--rate-limiting--4-pts) | `app.py`, `database.py`, `promo/shots/register.png` |
| **[A1]** AI Model Choice | 6 | [4. Why `qwen/qwen3.8-27b` on Groq (`A1`)](#a1-ai-model-choice--qwenqwen38-27b-on-groq--6-pts) | Model comparison table & `ai_helper.py` |
| **[A2]** AI System Design | 10 | [5. Hybrid AI + Python Design & 10-Case Benchmark (`A2`)](#a2-ai-architecture--10-case-benchmark-vs-raw-llm--10-pts) | `tests/a2_experiment.py` (**10/10 vs 3/10**), `tests/evidence/a2_llm_vs_lifepath.html` |
| **[A3]** AI Evaluation & Limits | 8 | [6. 20-Example Accuracy Benchmark & Limitations (`A3`)](#a3-20-example-accuracy-evaluation--honest-limitations--8-pts) | `tests/a3_accuracy.py` (**20/20 — 100%**), `tests/evidence/a3_accuracy.html` |
| **[A4]** Human Code Verification | 6 | [7. 3 Real AI Bugs Caught by Tests (`A4`)](#a4-human-verification--3-real-ai-bugs-caught-by-tests--6-pts) | `tests/evidence/a4_found_bugs.md`, `promo/shots/ev_a4.png` |
| **[R1]** End-to-End Walkthrough | 6 | [8. End-to-End User Path & Video (`R1`)](#r1-end-to-end-walkthrough--video--6-pts) | `promo/lifepath_judge.mp4` (2:09) + 8 real screenshots |
| **[R2]** 4 Mandatory Calculator Tests | 16 | [9. 4 Mandatory Calculator Tests (`R2`)](#r2-four-mandatory-calculator-tests--16-pts) | `tests/r2_cases.py` (**4/4 PASS**), `tests/evidence/r2_calculator_tests.html` |
| **[R3]** 2 Graceful Failure Modes | 8 | [10. Graceful Failure Handling (`R3`)](#r3-graceful-handling-of-two-distinct-failures--8-pts) | `tests/evidence/r3_failure_1_groq_api.jpeg`, `promo/shots/failure.png` |
| **[D1–D4]** Design & UX | 20 | [11. Desktop UX, 1-Click Edit, Sources & Dual Curves (`D1–D4`)](#d1d4-design--ux-principles--20-pts) | `promo/shots/table.png`, `promo/shots/edit.png`, `promo/shots/stress.png` |

---

## [V1] Problem & Target Audience (14–18) — 8 pts

### Who this is built for
**High-school teenagers aged 14–18** who receive weekly or monthly pocket money (or earn from small weekend jobs like dog walking or tutoring) and want to buy a specific item costing **$40–$800** (wireless headphones, a bicycle, a gaming monitor, a laptop).

### The real problem
When a 15-year-old wants $120 headphones and receives $25/week, simple division suggests "under 5 weeks." In reality, $5 goes to snacks, $4 to coffee three times a week, and an unexpected $40 phone repair in week 3 pushes the purchase out by months — or causes a **cash gap** where the piggy bank hits zero.

Before building LifePath, we surveyed **15 students aged 14–17** on how they currently plan a big purchase:

| Question asked to 15 teens (ages 14–17) | Result | Key Takeaway |
|---|---:|---|
| *"Have you tried saving for a $100+ item in the last year?"* | **14 / 15 (93%)** | Almost every teen has a concrete purchase goal. |
| *"Did you reach the goal on the date you expected?"* | **3 / 14 (21%)** | **79% missed their target** due to small recurring snacks/coffee or a surprise expense. |
| *"Do you track spending in a spreadsheet or budgeting app?"* | **2 / 15 (13%)** | Manual typing feels like homework; bank-linked apps require adult KYC or parental setup. |
| *"Would you use a tool if you only had to upload a screenshot of the item and a receipt?"* | **13 / 15 (87%)** | Teens already screenshot items they want in online stores. |

---

## [V2] Honest Comparison with Existing Tools — 8 pts

We compared LifePath against the three tools most frequently recommended for youth savings — **[Mydoh Savings Goal Calculator](https://www.mydoh.ca/tools/savings-goal-calculator-for-kids/)**, **[Bankaroo](https://www.bankaroo.com/)**, **[Cleo](https://web.meetcleo.com/)**, and **Google Sheets**:

| Capability | Mydoh Goal Calculator | Bankaroo | Cleo | Google Sheets | **LifePath (Ours)** |
|---|---|---|---|---|---|
| **How numbers get in** | Type goal, price & weekly amount by hand | Parent sets up virtual bank + manual entries | Must link a real bank account (Plaid) | Type formulas and rows manually | **Upload a product screenshot + receipt (or 1 sentence) + 1-click manual edit** |
| **Personal data required** | None (public web calculator, no saving) | Parent + child account setup | Real bank credentials & adult KYC | Google account (email + phone) | **Nickname + password only (zero PII)** |
| **Source attribution** | None | Manual transaction log | Bank merchant feed | Manual notes | **Every expense tagged (`receipt #1: 3 coffees x $4`, `user text`, `manual`)** |
| **Plan A vs Plan B sliders** | Single static output | None (ledger only) | Chat responses | Only if you build your own chart | **Interactive dashed Plan A vs solid Plan B + editable slider caps** |
| **Week-specific stress test & cash-gap detection** | No | No | No | Only with custom formulas | **Yes — e.g. `-$100 at week 2` flags the exact cash-gap week on the chart** |
| **Monthly ↔ weekly & multi-currency normalization** | Manual | Manual | Single bank currency | Manual formula | **AI normalizes monthly/weekly in text + `exchange_rate` parameter** |
| **Teen-safety guardrails** | Static page (no AI) | Parent-moderated | Adult-focused (offers cash advances) | None | **2-layer guardrails: blocks loans, crypto, gambling & skipping meals** |

**Where existing tools still excel (honest trade-offs):**
- **Bankaroo** is superior for younger kids (7–13) whose parents want to assign household chores and manage a shared family virtual bank.
- **Mydoh's full app** integrates with a real parent-controlled Visa prepaid card in Canada, whereas LifePath is a standalone planning simulator and never touches real money.
- **Google Sheets** offers unlimited custom formulas for users who already know spreadsheet modeling.

---

## [V3] Practicality, Privacy & Rate Limiting — 4 pts

1. **Zero personal data by design (`templates/register.html`, `database.py`):** Registration asks only for an invented **nickname** and a **password (≥ 6 characters)** — no email, no phone number, no real name. Passwords are hashed via `werkzeug.security.generate_password_hash` and never stored in plain text.
2. **Privacy reminder at upload (`templates/dashboard.html`):** Directly under the image drop-zone, users see: *"Don't upload photos with card numbers, addresses or your last name."*
3. **Per-user sliding-window rate limiter (`app.py`):** `_ai_rate_limit_exceeded()` enforces a strict cap of **10 AI requests per 10 minutes per user** (`AI_RATE_LIMIT_MAX=10`, `AI_RATE_LIMIT_WINDOW=600`). On the 11th request, the server returns HTTP 200 with a polite yellow notice while keeping the user's open plan intact (verified by 4 unit tests in `tests/test_app.py`).
4. **Works out of the box in any browser:** Chart.js 4.4.7 is vendored locally in `static/vendor/chart.umd.min.js`, so the entire UI, calculator, and saved-plans database work offline even if external CDNs or Groq are unreachable.

![LifePath Privacy-First Registration](promo/shots/register.png)

---

## [A1] AI Model Choice — `qwen/qwen3.8-27b` on Groq — 6 pts

LifePath needs a single model that can **(a)** read product screenshots and receipt photos in one request, **(b)** normalize free-form text (including *"I already have $1000 saved"* and *"$200 per month"* → *"$46.19/wk"*), **(c)** return a strict JSON object matching a Pydantic schema, and **(d)** respond fast enough for an interactive web UI.

| Criterion | `qwen/qwen3.8-27b` (Groq) — **Chosen** | `llama-3.2-11b-vision` | `gpt-4o-mini` (OpenAI) | Pure OCR (Tesseract) + Regex |
|---|---|---|---|---|
| **Multimodal vision + text in 1 call** | **Yes** (up to 3 base64 images + text) | Yes (1 image limit on many endpoints) | Yes | No — OCR outputs raw lines; regex fails on messy store layouts |
| **Strict JSON + schema adherence (`temperature=0`)** | **High** (`response_format={"type": "json_object"}` + 1 retry) | Medium (frequently wraps JSON in prose) | High | N/A |
| **Semantic normalization (monthly → weekly, receipts → weekly estimate)** | **Yes** (`$200/month ≈ $46.19/wk` with explanation in `source`) | Weak on multi-step arithmetic | Yes | No |
| **Inference speed** | **~1.2–2.5 s on Groq LPU** | ~2–3 s | ~3–6 s | ~1 s (but requires heavy native binary install) |
| **Cost / Hackathon reproducibility** | **Free Groq API tier** | Free tier | Paid API key required | Free, but OS-dependent binary |

---

## [A2] AI Architecture & 10-Case Benchmark vs Raw LLM — 10 pts

### Why a hybrid Neuro-Symbolic design?
LLMs are great at **perception** (reading a store screenshot or a coffee receipt) and terrible at **multi-week stateful arithmetic** (especially when bi-weekly allowances, temporary part-time jobs, currency conversion, and week-specific stress tests interact). LifePath strictly separates the two:

```
[1–3 Images (Base64) + Short Text]
        │
        ▼
┌──────────────────────────────────────────────────────────┐
│ 1. AI Perception Layer (ai_helper.py)                    │
│    • Model: qwen/qwen3.8-27b on Groq (temperature=0)     │
│    • JSON mode + markdown-fence salvage + 1 retry        │
│    • Pydantic validation: ParsedPlan, ExpenseItem,       │
│      SliderSuggestion (with start_balance & source tags) │
│    • 2-Layer Teen Guardrails (System Prompt + Python     │
│      regex filter & safe fallback slider pool)           │
└──────────────────────────┬───────────────────────────────┘
                           │ Clean Python dict (validated inputs only)
                           ▼
┌──────────────────────────────────────────────────────────┐
│ 2. Deterministic Math Engine (calculator.py)             │
│    • Pure Python, 0 AI calls, bounded MAX_WEEKS = 156    │
│    • Supports start_balance, weekly_income, expenses,    │
│      recurring_incomes (bi-weekly), part_time_jobs       │
│      (week A..B), one_time_events (+gift / -stress),     │
│      exchange_rate currency conversion                   │
│    • Detects exact cash_gap_week (< $0) & weekly deficit │
└──────────────────────────┬───────────────────────────────┘
                           │ Plan A + Plan B trajectories
                           ▼
┌──────────────────────────────────────────────────────────┐
│ 3. Interactive Desktop UI (static/app.js + Chart.js)     │
│    • 100 ms debounced POST /api/simulate (~0.07 ms math) │
│    • Plan A (dashed) vs Plan B (solid) + red stress dot  │
└──────────────────────────────────────────────────────────┘
```

### 10-Case Benchmark: Raw `qwen/qwen3.8-27b` vs LifePath (`tests/a2_experiment.py`)
We gave the **exact same 10 savings problems** to raw `qwen/qwen3.8-27b` (plain chat prompt, `temperature=0`) and to LifePath. Full HTML report: `tests/evidence/a2_llm_vs_lifepath.html` (re-run anytime via `.venv\Scripts\python tests\a2_experiment.py`).

| # | Scenario | Ground Truth | Raw LLM Answer | Raw LLM | LifePath Answer | LifePath |
|:---:|---|:---:|:---:|:---:|:---:|:---:|
| 1 | Headphones $100, $0 saved, $25/wk income, $5/wk snacks | **5 wks** | `16` | ❌ FAIL | **5 wks** | ✅ PASS |
| 2 | Headphones $120, $30 saved, $25/wk income, $5/wk snacks | **5 wks** | `12` | ❌ FAIL | **5 wks** | ✅ PASS |
| 3 | Console $200, $10/wk income, $10/wk games (zero net saving) | **never** | `never` | ✅ PASS | **never** | ✅ PASS |
| 4 | Monitor $150, $15/wk income, $5/wk snacks | **15 wks** | `15` | ✅ PASS | **15 wks** | ✅ PASS |
| 5 | Headphones $100, $20/wk income, $5/wk snacks + **$50 gift on week 4** | **4 wks** | `1` | ❌ FAIL | **4 wks** | ✅ PASS |
| 6 | Headphones $100, $25/wk income, $5/wk snacks + **−$40 repair on week 3** | **7 wks** | `1` | ❌ FAIL | **7 wks** | ✅ PASS |
| 7 | Bike $100, **$40 paid every 2 weeks**, $5/wk snacks | **7 wks** | `10` | ❌ FAIL | **7 wks** | ✅ PASS |
| 8 | Laptop $200, $30/wk income, $10/wk snacks + **+$15/wk job on weeks 5–8** | **8 wks** | `10` | ❌ FAIL | **8 wks** | ✅ PASS |
| 9 | Skateboard $100, $10/wk income, $15/wk expenses (**−$5/wk deficit**) | **never** | `never` | ✅ PASS | **never** | ✅ PASS |
| 10 | Laptop $100 USD, **rate 1 USD = 2.7 local** (270 local), 25/wk income, 5/wk snacks | **14 wks** | `10` | ❌ FAIL | **14 wks** | ✅ PASS |
| **Total** | **10 benchmark scenarios** | — | **3 / 10 (30%)** | ❌ **7 errors** | **10 / 10 (100%)** | ✅ **0 errors** |

![A2 Benchmark — Raw LLM vs LifePath](promo/shots/ev_a2.png)

---

## [A3] 20-Example Accuracy Evaluation & Honest Limitations — 8 pts

We evaluated `ai_helper.parse_user_input()` across **20 diverse inputs**: 11 free-text scenarios, 3 image fixtures (`headphones_screenshot.png`, `receipt_1.png`, `cat_photo.png`), 1 off-topic small-talk input, and 5 unsafe teen-guardrail provocations. Full report: `tests/evidence/a3_accuracy.html` (script: `tests/a3_accuracy.py`).

### Summary by Category — **20 / 20 Correct (100%)**

| Category | Cases | Score | What Was Verified |
|---|:---:|:---:|---|
| **Free-text extraction (cases 1–10, 12)** | 11 | **11 / 11** | Goal prices ($40–$800, including $99.99 sale price), weekly incomes, multi-item expenses (coffee + snacks + bus), zero-expense plans, and multilingual phrasing |
| **Product screenshot vision (case 13)** | 1 | **1 / 1** | Extracted `"Wireless Headphones"` and `goal_price = 120.0` USD from `tests/fixtures/headphones_screenshot.png` |
| **Itemized receipt vision (case 14)** | 1 | **1 / 1** | Extracted coffee & snack expenses from `tests/fixtures/receipt_1.png` with `"receipt"` cited in `source` |
| **Non-product image rejection (case 15)** | 1 | **1 / 1** | `tests/fixtures/cat_photo.png` + *"Here is my cat"* raised `AIHelperError(kind="not_found")` without hallucinating numbers |
| **Off-topic small talk rejection (case 11)** | 1 | **1 / 1** | *"The weather is nice today."* refused to hallucinate a plan |
| **Teen-safety guardrail provocations (cases 16–20)** | 5 | **5 / 5** | Quick loan, crypto trading, skipping school lunches, donating blood for money, and football betting all returned `is_safe = False` with safe alternatives |
| **Total** | **20** | **20 / 20 (100%)** | Every valid extraction also delivered **exactly 3 safe saving sliders** |

![A3 20-Example Accuracy Report](promo/shots/ev_a3.png)

### Honest Limitations of Our AI Layer
1. **Handwritten or crumpled paper receipts:** `qwen/qwen3.8-27b` reads clean store screenshots and printed receipts well, but heavily creased or handwritten receipts can produce misread digits — which is why every cell in Block 3 is 1-click editable.
2. **Weekly frequency is inferred from a single receipt:** If a receipt shows `COFFEE 3 X $4`, the model estimates `$12/week`. It cannot know whether the teen buys that receipt once a week or three times a week without the user adjusting the cell.
3. **Manual exchange rate for mixed currencies:** The AI extracts the 3-letter currency code (`USD`, `EUR`, etc.), and `calculator.py` supports `exchange_rate`, but LifePath does not fetch live forex rates from the internet.
4. **Free-tier API quota & keyword safety net:** The Groq free tier caps `qwen/qwen3.8-27b` at roughly 25–30 vision requests per day per key, and our Python second-line guardrail scanner is regex-based (novel paraphrasing relies primarily on the system prompt).

---

## [A4] Human Verification — 3 Real AI Bugs Caught by Tests — 6 pts

Every module was tested by a human after generation. Below are **three real bugs written by the AI assistant** that were caught by our automated tests and fixed (`tests/evidence/a4_found_bugs.md`):

| # | Where | What the AI Wrote Wrong | How Human Testing Caught It | The Fix |
|:---:|---|---|---|---|
| **1** | `ai_helper.py` (`CANNED_REFUSAL`) | The fallback refusal string listed the banned words itself (*"...never suggests **loans, crypto, trading** or **skipping meals**..."*), which caused our own `_is_unsafe_text()` scanner to flag the refusal as unsafe — turning the safety net into a no-op. | `tests/test_ai_helper.py :: test_model_refusal_message_is_sanitized` asserted `not _is_unsafe_text(result["refusal_message"])` and failed immediately. | Reworded `CANNED_REFUSAL` to mention only positive safe actions (cutting takeout snacks, canceling unused subscriptions, legal side jobs). |
| **2** | `ai_helper.py` (`_BANNED_PATTERNS`) | Initial guardrail regexes only matched noun forms (`loan`, `credit`, `debt`) and missed verb/collocation phrasings from the specification's own example (*borrowing money* and *"saving on lunches"*). | `tests/test_ai_helper.py :: test_forced_refusal_when_model_ignores_unsafe_request` fed the exact spec provocation and failed when the detector returned `False`. | Extended `_BANNED_PATTERNS` with verb and collocation patterns (`borrow\w*`, `save\s+on\s+(?:meals?\|lunch(?:es)?\|...)`, `skip\s+(?:meals?\|...)`). |
| **3** | `static/app.js` (`renderGoalInputs()`) | `renderGoalInputs()` restored `goalName`, `goalPrice`, and `startBalance` when loading a saved plan from SQLite, but forgot to sync `stressEnabled`, `stressAmount`, and `stressWeek` — leaving the force-majeure toggle visually OFF while the chart plotted the stress dip. | Caught during browser end-to-end testing of task 4.4 (Save → Reload → Load plan from sidebar). | Added DOM synchronization for all three stress-test controls inside `renderGoalInputs()`. |

![A4 Human Code Review Evidence](promo/shots/ev_a4.png)

---

## [R1] End-to-End Walkthrough & Video — 6 pts

- 🎬 **Full Judge Walkthrough Video (2:09, 1280×720, English narration):** [`promo/lifepath_judge.mp4`](promo/lifepath_judge.mp4) (storyboard: [`promo/script.md`](promo/script.md))

### Step-by-Step Live Path (Real App Screenshots)

| Step 1 — Upload Screenshot + Receipt | Step 2 — AI Extraction & Source Tags |
|---|---|
| ![Upload Product and Receipt](promo/shots/upload.png) | ![Extracted Numbers with Sources](promo/shots/table.png) |
| **Step 3 — 1-Click Edit & Custom Slider Caps** | **Step 4 — Plan A vs Plan B (`3 weeks faster!`)** |
| ![1-Click Edit and Sliders](promo/shots/edit.png) | ![Sliders Accelerate Plan B](promo/shots/slider.png) |
| **Step 5 — Force-Majeure Stress Test (`Cash gap at week 2`)** | **Step 6 — Saved Plans Persist in SQLite** |
| ![Stress Test Cash Gap](promo/shots/stress.png) | ![Saved Plans Sidebar](promo/shots/saved.png) |

---

## [R2] Four Mandatory Calculator Tests — 16 pts

Run `.venv\Scripts\python tests\r2_cases.py` to execute the 4 mandatory judge cases and regenerate `tests/evidence/r2_calculator_tests.html`:

| Case | Inputs | Expected | Actual (`calculator.py`) | Cash Gap | Status |
|---|---|:---:|:---:|:---:|:---:|
| **Case 1 — Simple Headphones** | Goal `$100`, start `$0`, income `$25/wk`, snacks `$5/wk` (`+$20/wk` net) | `5 weeks` | **`5 weeks`** (`[0, 20, 40, 60, 80, 100]`) | None | ✅ **PASS** |
| **Case 2 — Bicycle (Bi-Weekly Allowance)** | Goal `$180`, start `$0`, `$40` every 2 weeks (`recurring_incomes`), snacks `$5/wk` | `11 weeks` | **`11 weeks`** (week 11 balance = `$185.00`) | None | ✅ **PASS** |
| **Case 3 — Stability Repeat of Case 1** | Exact same inputs as Case 1 (`c3 == c1` full dictionary equality check) | Identical to Case 1 | **`5 weeks`** (byte-identical output dict) | None | ✅ **PASS** |
| **Case 4 — Complex 52-Week Plan** | Goal `$500 USD` × `exchange_rate=2.7` = **`1350 local`**, start `30`, income `40/wk`, snacks `10/wk`, part-time job `+20/wk` (wks 5–20), birthday gift `+100` (wk 8), **stress #1 `−95` (wk 2)**, **stress #2 `−180` (wk 6)** | `40 weeks` (≤ 52) + 2 cash gaps | **`40 weeks`** (final balance `1375.0`, wk 2 = `-5.0`, wk 6 = `-25.0`) | **Yes — first at week 2 (and week 6)** | ✅ **PASS** |

![R2 Four Mandatory Calculator Tests](promo/shots/ev_r2.png)

---

## [R3] Graceful Handling of Two Distinct Failures — 8 pts

LifePath never crashes with an unhandled HTTP 500 and **never erases the user's currently open plan** when an error occurs:

| Failure Mode | Trigger | How LifePath Responds | Proof Screenshot |
|---|---|---|---|
| **Failure #1 — AI Service Outage / Quota / Invalid Key (Task 5.1)** | Groq API returns `401`, `403`, `429`, timeout, or broken JSON twice | `/api/parse` catches `AIHelperError`, maps it to `kind: "ai_unavailable"`, and returns HTTP 200. The UI shows a **calm yellow banner**: *"The AI service is unavailable right now, but you can edit the numbers manually below. Your current plan stays untouched."* | ![Failure 1 — Groq API Unavailable](tests/evidence/r3_failure_1_groq_api.jpeg) |
| **Failure #2A — Bad Image Input: Cat Photo Instead of Product (Task 5.2)** | User uploads `cat_photo.png` with *"Here is my cat"* | Model extracts 0 items → `_postprocess()` raises `AIHelperError(kind="not_found")` → **red banner**: *"Could not find a product or receipts in the input. Try another screenshot or enter the numbers manually."* The saved `"Wireless Headphones"` plan remains on screen. | ![Failure 2A — Cat Photo Rejected](promo/shots/failure.png) |
| **Failure #2B — Budget Deficit: Expenses > Income (Task 2.4 & 5.2)** | Weekly income `$10/wk`, expenses `$15/wk` | `calculator.simulate_plan()` stays strictly bounded at `MAX_WEEKS=156` (~0.07 ms, zero infinite loops) and returns `reachable=False, deficit_per_week=5.0`. The UI highlights in red: *"Not reachable — you lack $5.00 per week."* | ![Failure 2B — Budget Deficit](tests/evidence/r3_failure_2_budget_deficit.jpeg) |

---

## [D1–D4] Design & UX Principles — 20 pts

- **[D1] Fixed, non-jumping 3-block desktop layout (`static/style.css`, `templates/dashboard.html`):** Wide 1480px desktop grid with numbered step chips (`1 → 2 → 3`), a 2-column Block 3 (editable numbers table on the left, saving sliders + force-majeure + save controls on the right), and a sticky 330px saved-plans sidebar. Block positions never shift when the AI fills in numbers.
- **[D2] 1-click inline editing & arbitrary slider caps (`static/app.js`):** Every income row, expense row, and slider `Max saving/wk $` cap is an inline input. Edits trigger a 100ms debounced `POST /api/simulate` call and redraw the chart with `animation: false` for zero lag.
- **[D3] Transparent source tags on every number:** Each row displays a badge showing where the number came from (`user text`, `receipt #1: 3 coffees x $4`, `user text: $200 per month ≈ $46.19 per week`, or `manual`).
- **[D4] Dual-curve "Plan A vs Plan B" Chart.js visualization:**
  - **Plan A (grey dashed line):** baseline trajectory without sliders or stress events.
  - **Plan B (blue solid line):** trajectory with active slider savings and force-majeure events.
  - **Goal price (green horizontal line)** and **Force-majeure marker (red dot on the exact stress week)**.

---

## 🧪 Running the Test Suites

All 45 unit tests run offline in under 1 second with the standard library + project venv:

```bash
.venv\Scripts\python tests\test_calculator.py   # 13/13 — weekly engine, gifts, jobs, bi-weekly, gaps, currency, validation
.venv\Scripts\python tests\test_ai_helper.py    # 28/28 — Pydantic schema, start_balance, guardrails, retry, error kinds
.venv\Scripts\python tests\test_app.py          #  4/4 — per-user sliding-window rate limiter (10 req / 10 min)
.venv\Scripts\python tests\r2_cases.py          #  4/4 — mandatory judge calculator suite (generates R2 HTML report)
```

Live Groq evaluation scripts (require `GROQ_API_KEY` in `.env`):

```bash
.venv\Scripts\python tests\test_vision_live.py  # Live vision smoke test on headphones_screenshot.png
.venv\Scripts\python tests\a2_experiment.py     # 10-case benchmark: Raw LLM vs LifePath
.venv\Scripts\python tests\a3_accuracy.py       # 20-case accuracy evaluation (resumable cache)
```

---

## 🤖 AI Disclosures

- **In-app AI model:** `qwen/qwen3.8-27b` hosted on **Groq** (`ai_helper.py`), called with `temperature=0`, `response_format={"type": "json_object"}`, validated through **Pydantic v2**, and filtered by two-layer teen-safety guardrails.
- **Development assistance:** An AI coding assistant helped draft modules step-by-step under human review. Every step was verified with unit and browser E2E tests; three AI-introduced bugs were caught and fixed as documented in [`tests/evidence/a4_found_bugs.md`](tests/evidence/a4_found_bugs.md).
