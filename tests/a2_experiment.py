"""Day 6 / task 6.3 — mini-experiment: pure LLM vs LifePath (A2).

The same 10 savings questions are asked to:
  - the RAW qwen/qwen3.8-27b model (plain chat, no JSON schema, no system
    prompt, no calculator), and
  - LifePath (deterministic calculator.simulate_plan + Pydantic pipeline).

We compare the "week when the goal becomes affordable" against the
unit-tested calculator result as ground truth. LifePath is expected to be
10/10 correct; the raw LLM typically slips on events, bi-weekly income,
deficits and currency conversion.

Run (needs GROQ_API_KEY in .env):  .venv\\Scripts\\python.exe tests\\a2_experiment.py
Output: console report + tests/evidence/a2_llm_vs_lifepath.html
"""

import html
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from ai_helper import DEFAULT_MODEL, _get_client
from calculator import simulate_plan
from evidence_utils import badge, save_page

EVIDENCE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "evidence")

# Each case: plain-English question for the raw LLM + the exact simulation
# inputs for LifePath + the hand-verified expected answer.
CASES = [
    {
        "id": 1,
        "question": (
            "I want to buy headphones that cost $100. I have $0 saved. "
            "I get $25 per week and spend $5 per week on snacks. "
            "In how many weeks will I have enough money? "
            "Answer with just a number."
        ),
        "sim": dict(goal_price=100, start_balance=0, weekly_income=25,
                    weekly_expenses=[{"name": "snacks", "amount": 5}]),
        "expected": 5,
    },
    {
        "id": 2,
        "question": (
            "Headphones cost $120. I already have $30 saved. "
            "I get $25 per week and spend $5 per week. "
            "In how many weeks will I afford them? Answer with just a number."
        ),
        "sim": dict(goal_price=120, start_balance=30, weekly_income=25,
                    weekly_expenses=[{"name": "snacks", "amount": 5}]),
        "expected": 5,
    },
    {
        "id": 3,
        "question": (
            "I want to buy a $200 console. I get $10 per week and I always "
            "spend $10 per week on games. Can I ever afford it, and in how "
            "many weeks? Answer with just a number, or 'never'."
        ),
        "sim": dict(goal_price=200, start_balance=0, weekly_income=10,
                    weekly_expenses=[{"name": "games", "amount": 10}]),
        "expected": None,  # unreachable: net saving is zero
    },
    {
        "id": 4,
        "question": (
            "A monitor costs $150. I get $15 per week and spend $5 per week. "
            "In how many weeks will I have enough? Answer with just a number."
        ),
        "sim": dict(goal_price=150, start_balance=0, weekly_income=15,
                    weekly_expenses=[{"name": "snacks", "amount": 5}]),
        "expected": 15,
    },
    {
        "id": 5,
        "question": (
            "I want headphones that cost $100. I get $20 per week and spend "
            "$5 per week. Also: on week 4 my grandma will give me a $50 gift. "
            "In how many weeks will I have enough? Answer with just a number."
        ),
        "sim": dict(goal_price=100, start_balance=0, weekly_income=20,
                    weekly_expenses=[{"name": "snacks", "amount": 5}],
                    one_time_events=[{"week": 4, "amount": 50, "label": "gift"}]),
        "expected": 4,
    },
    {
        "id": 6,
        "question": (
            "I want headphones that cost $100. I get $25 per week and spend "
            "$5 per week. On week 3 my old headphones break and I must spend "
            "$40 on repairs. In how many weeks will I have enough? "
            "Answer with just a number."
        ),
        "sim": dict(goal_price=100, start_balance=0, weekly_income=25,
                    weekly_expenses=[{"name": "snacks", "amount": 5}],
                    one_time_events=[{"week": 3, "amount": -40, "label": "repair"}]),
        "expected": 7,
    },
    {
        "id": 7,
        "question": (
            "I want to buy a $100 bike. I do not get weekly money: I get $40 "
            "every 2 weeks. I spend $5 each week on snacks. "
            "In how many weeks will I have enough? Answer with just a number."
        ),
        "sim": dict(goal_price=100, start_balance=0, weekly_income=0,
                    weekly_expenses=[{"name": "snacks", "amount": 5}],
                    recurring_incomes=[{"amount": 40, "every_n_weeks": 2, "start_week": 1}]),
        "expected": 7,
    },
    {
        "id": 8,
        "question": (
            "A laptop costs $200. I get $30 per week and spend $10 per week. "
            "I will also work a small job that pays $15 extra per week, from "
            "week 5 to week 8 only. In how many weeks will I have enough? "
            "Answer with just a number."
        ),
        "sim": dict(goal_price=200, start_balance=0, weekly_income=30,
                    weekly_expenses=[{"name": "snacks", "amount": 10}],
                    part_time_jobs=[{"start_week": 5, "end_week": 8, "amount_per_week": 15}]),
        "expected": 8,
    },
    {
        "id": 9,
        "question": (
            "I want a $100 skateboard. I get $10 per week but I always spend "
            "$15 per week. In how many weeks will I have enough? "
            "Answer with just a number, or 'never'."
        ),
        "sim": dict(goal_price=100, start_balance=0, weekly_income=10,
                    weekly_expenses=[{"name": "snacks", "amount": 15}]),
        "expected": None,  # unreachable: lacks $5 per week
    },
    {
        "id": 10,
        "question": (
            "A laptop costs $100 USD. My pocket money is in another currency: "
            "I get 25 som per week and spend 5 som per week. The exchange rate "
            "is 1 USD = 2.7 som. In how many weeks will I have enough? "
            "Answer with just a number."
        ),
        "sim": dict(goal_price=100, start_balance=0, weekly_income=25,
                    weekly_expenses=[{"name": "snacks", "amount": 5}],
                    exchange_rate=2.7),
        "expected": 14,
    },
]


# ---------------------------------------------------------------------------
# LifePath side (deterministic ground truth, cross-checked by asserts)
# ---------------------------------------------------------------------------


def lifepath_answers() -> dict:
    answers = {}
    for case in CASES:
        result = simulate_plan(**case["sim"])
        # Assert the deterministic engine matches the hand-verified value.
        if case["expected"] is None:
            assert result["reachable"] is False, f"case {case['id']}: expected unreachable"
            answers[case["id"]] = "never"
        else:
            assert result["weeks_to_goal"] == case["expected"], (
                f"case {case['id']}: got {result['weeks_to_goal']}, "
                f"expected {case['expected']}"
            )
            answers[case["id"]] = str(case["expected"])
    return answers


# ---------------------------------------------------------------------------
# Raw LLM side
# ---------------------------------------------------------------------------


def ask_raw_llm(client, question: str) -> str:
    response = client.chat.completions.create(
        model=DEFAULT_MODEL,
        messages=[{"role": "user", "content": question}],
        temperature=0,
        max_tokens=400,
    )
    return (response.choices[0].message.content or "").strip()


def parse_llm_answer(raw: str):
    """Return ("never", text) or (int weeks, text) or (None, text)."""
    text = re.sub(r"<think>.*?</think>", "", raw, flags=re.DOTALL).strip()
    lowered = text.lower()
    if re.search(r"\bnever\b|\bnot possible\b|cannot|can't|won't (be able to )?(reach|afford)|impossible", lowered):
        return "never", text
    match = re.search(r"\d+", text)
    if match:
        return int(match.group()), text
    return None, text


# ---------------------------------------------------------------------------
# Evidence rendering
# ---------------------------------------------------------------------------


def render(rows: list[dict], llm_ok: int, lp_ok: int) -> str:
    parts = [
        "<h2>The same 10 questions, two brains</h2>",
        '<div class="card summary">',
        f"<b>Raw LLM (qwen/qwen3.8-27b, plain chat): {llm_ok}/10 correct.</b><br>",
        f"<b>LifePath (Pydantic JSON + deterministic Python calculator): "
        f"{lp_ok}/10 correct.</b><br>",
        '<span class="muted">Ground truth = calculator.simulate_plan, covered by '
        "the unit test suite (13 calculator tests).</span>",
        "</div>",
        '<div class="card"><table>',
        "<tr><th>#</th><th>Scenario</th><th>Correct answer</th>"
        "<th>Raw LLM said</th><th>LLM</th><th>LifePath</th></tr>",
    ]
    for row in rows:
        llm_said = html.escape((row["llm_text"] or "")[:90])
        parts.append(
            f"<tr><td>{row['id']}</td>"
            f"<td>{html.escape(row['short'])}</td>"
            f"<td class='num'>{row['correct']}</td>"
            f"<td class='muted'>{llm_said}</td>"
            f"<td>{badge(row['llm_ok'])}</td>"
            f"<td>{badge(row['lp_ok'])}</td></tr>"
        )
    parts.append("</table></div>")
    parts.append(
        '<div class="card"><h2 style="margin-top:0">Why it matters (A2)</h2>'
        "<ul class='limit'>"
        "<li>The raw LLM has no deterministic week-by-week engine, so exact "
        "weeks drift on one-off events, bi-weekly paydays and stress tests.</li>"
        "<li>LifePath uses the LLM only to <i>read</i> inputs; every number "
        "the user sees comes from our tested Python calculator.</li>"
        "<li>Same answer every time — provable by re-running this script "
        "(LifePath column never changes).</li>"
        "</ul></div>"
    )
    return "".join(parts)


def main() -> int:
    lp = lifepath_answers()
    client = _get_client()

    rows = []
    llm_ok = 0
    lp_ok = 0
    for case in CASES:
        raw = ask_raw_llm(client, case["question"])
        claim, text = parse_llm_answer(raw)
        correct = "never" if case["expected"] is None else str(case["expected"])
        llm_correct = (claim == "never" and case["expected"] is None) or (
            isinstance(claim, int) and case["expected"] is not None and claim == case["expected"]
        )
        lp_correct = lp[case["id"]] == correct
        llm_ok += int(llm_correct)
        lp_ok += int(lp_correct)
        rows.append(
            {
                "id": case["id"],
                "short": case["question"][:70] + "...",
                "correct": correct,
                "llm_text": text.replace("\n", " "),
                "llm_ok": llm_correct,
                "lp_ok": lp_correct,
            }
        )
        print(f"case {case['id']:>2}: correct={correct:<5} LLM={claim!s:<6} "
              f"{'OK' if llm_correct else 'WRONG'} | LifePath {lp[case['id']]} OK")
        time.sleep(0.5)  # be polite to the API

    print(f"\nRaw LLM: {llm_ok}/10, LifePath: {lp_ok}/10")
    page = save_page(
        os.path.join(EVIDENCE, "a2_llm_vs_lifepath.html"),
        "A2 — raw LLM vs LifePath (10 cases)",
        render(rows, llm_ok, lp_ok),
    )
    print(f"evidence page: {page}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
