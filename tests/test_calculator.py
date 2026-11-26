"""Acceptance tests for the LifePath savings calculator (Day 2).

Run with the project virtual environment:

    .venv\\Scripts\\python.exe tests\\test_calculator.py

Plain asserts are used on purpose: the task forbids pulling in tech that is
not listed in the spec, so no external test framework is required.
"""

import os
import sys

# Allow running from any working directory.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from calculator import MAX_WEEKS, describe_plan, simulate_plan


# ---------------------------------------------------------------------------
# Task 2.1 — core weekly simulation
# ---------------------------------------------------------------------------


def test_simple_headphones_five_weeks():
    # Spec check: goal $100, income $25/wk, expenses $5/wk -> exactly 5 weeks.
    result = simulate_plan(
        goal_price=100,
        start_balance=0,
        weekly_income=25,
        weekly_expenses=[{"name": "snacks", "amount": 5}],
    )
    assert result["reachable"] is True
    assert result["weeks_to_goal"] == 5
    assert result["cash_gap"] is False
    assert result["weekly_balance"] == [0.0, 20.0, 40.0, 60.0, 80.0, 100.0]


def test_goal_already_reached():
    result = simulate_plan(goal_price=100, start_balance=150, weekly_income=0)
    assert result["reachable"] is True
    assert result["weeks_to_goal"] == 0
    assert result["weekly_balance"] == [150.0]


# ---------------------------------------------------------------------------
# Task 2.2 — one-time events and part-time jobs
# ---------------------------------------------------------------------------


def test_gift_event_shifts_goal_earlier():
    # Gift +$50 on week 4: balance jumps 60 -> 130, goal moves from week 5 to 4.
    result = simulate_plan(
        goal_price=100,
        start_balance=0,
        weekly_income=25,
        weekly_expenses=[{"name": "snacks", "amount": 5}],
        one_time_events=[{"week": 4, "amount": 50, "label": "birthday gift"}],
    )
    assert result["weeks_to_goal"] == 4
    assert result["weekly_balance"][3] == 60.0
    assert result["weekly_balance"][4] == 130.0


def test_part_time_job_accelerates_savings():
    # Job +$15/wk on weeks 5..8 raises weekly net from 20 to 35.
    # Same plan without the job would need 10 weeks; with it — 8 weeks.
    result = simulate_plan(
        goal_price=200,
        start_balance=0,
        weekly_income=30,
        weekly_expenses=[{"name": "snacks", "amount": 10}],
        part_time_jobs=[
            {"start_week": 5, "end_week": 8, "amount_per_week": 15, "label": "dog walking"}
        ],
    )
    assert result["weeks_to_goal"] == 8
    assert result["weekly_balance"][4] == 80.0
    assert result["weekly_balance"][5] == 115.0


def test_recurring_biweekly_income():
    # $40 every 2 weeks instead of a weekly allowance (judge test-suite case).
    result = simulate_plan(
        goal_price=100,
        start_balance=0,
        weekly_expenses=[{"name": "snacks", "amount": 5}],
        recurring_incomes=[{"amount": 40, "every_n_weeks": 2, "start_week": 1}],
    )
    assert result["weeks_to_goal"] == 7
    assert result["weekly_balance"][:3] == [0.0, 35.0, 30.0]


# ---------------------------------------------------------------------------
# Task 2.3 — stress events and cash gap detection
# ---------------------------------------------------------------------------


def test_stress_event_on_week_one_creates_cash_gap():
    # Emergency -$40 on week 1 with an empty piggy bank: balance = -20.
    result = simulate_plan(
        goal_price=100,
        start_balance=0,
        weekly_income=25,
        weekly_expenses=[{"name": "snacks", "amount": 5}],
        one_time_events=[{"week": 1, "amount": -40, "label": "broken earbuds"}],
    )
    assert result["cash_gap"] is True
    assert result["cash_gap_week"] == 1
    assert result["weekly_balance"][1] == -20.0
    assert result["reachable"] is True
    assert result["weeks_to_goal"] == 7


def test_stress_event_without_gap_only_slows_down():
    # Emergency -$40 on week 3: balance dips 40 -> 20 but stays positive.
    result = simulate_plan(
        goal_price=100,
        start_balance=0,
        weekly_income=25,
        weekly_expenses=[{"name": "snacks", "amount": 5}],
        one_time_events=[{"week": 3, "amount": -40, "label": "broken earbuds"}],
    )
    assert result["cash_gap"] is False
    assert result["weekly_balance"][3] == 20.0
    assert result["weeks_to_goal"] == 7


# ---------------------------------------------------------------------------
# Task 2.4 — unreachable plans must not hang
# ---------------------------------------------------------------------------


def test_expenses_above_income_report_deficit():
    # Income $10, expenses $15 -> "you lack $5 per week", bounded simulation.
    result = simulate_plan(
        goal_price=100,
        start_balance=0,
        weekly_income=10,
        weekly_expenses=[{"name": "games", "amount": 15}],
    )
    assert result["reachable"] is False
    assert result["deficit_per_week"] == 5.0
    assert result["weeks_simulated"] == MAX_WEEKS  # loop stayed bounded
    assert result["cash_gap"] is True
    assert result["cash_gap_week"] == 1


def test_zero_net_worth_never_reaches_goal():
    # Income equals expenses: balance is flat zero forever.
    result = simulate_plan(
        goal_price=100,
        start_balance=0,
        weekly_income=20,
        weekly_expenses=[{"name": "snacks", "amount": 20}],
    )
    assert result["reachable"] is False
    assert result["deficit_per_week"] == 0.0
    assert result["cash_gap"] is False
    assert result["weekly_balance"][MAX_WEEKS] == 0.0


# ---------------------------------------------------------------------------
# Task 2.5 — currency conversion
# ---------------------------------------------------------------------------


def test_currency_conversion():
    # $100 goal at rate 2.7 becomes 270.0 in local currency; with a $20/wk
    # net it takes 14 weeks (13 * 20 = 260 < 270, 14 * 20 = 280 >= 270).
    result = simulate_plan(
        goal_price=100,
        start_balance=0,
        weekly_income=25,
        weekly_expenses=[{"name": "snacks", "amount": 5}],
        exchange_rate=2.7,
    )
    assert result["goal_price_local"] == 270.0
    assert result["weeks_to_goal"] == 14


# ---------------------------------------------------------------------------
# describe_plan messages (used by the UI later)
# ---------------------------------------------------------------------------


def test_describe_plan_messages():
    ok = simulate_plan(
        goal_price=100, weekly_income=25, weekly_expenses=[{"name": "snacks", "amount": 5}]
    )
    assert "5 week(s)" in describe_plan(ok)

    deficit = simulate_plan(
        goal_price=100, weekly_income=10, weekly_expenses=[{"name": "games", "amount": 15}]
    )
    assert "$5.00 per week" in describe_plan(deficit)

    gap = simulate_plan(
        goal_price=100,
        weekly_income=25,
        weekly_expenses=[{"name": "snacks", "amount": 5}],
        one_time_events=[{"week": 1, "amount": -40}],
    )
    assert "cash gap at week 1" in describe_plan(gap)


# ---------------------------------------------------------------------------
# Robustness — bad input must raise, never crash silently
# ---------------------------------------------------------------------------


def test_invalid_input_raises_value_error():
    bad_inputs = [
        {"goal_price": -100},
        {"goal_price": 100, "start_balance": -1},
        {"goal_price": 100, "weekly_income": -5},
        {"goal_price": 100, "weekly_expenses": [{"name": "x", "amount": -1}]},
        {"goal_price": 100, "weekly_expenses": [{"name": "x", "amount": "cheap"}]},
        {"goal_price": 100, "one_time_events": [{"week": 0, "amount": 10}]},
        {"goal_price": 100, "one_time_events": [{"week": 1, "amount": "rich"}]},
        {"goal_price": 100, "part_time_jobs": [{"start_week": 5, "end_week": 2, "amount_per_week": 10}]},
        {"goal_price": 100, "part_time_jobs": [{"start_week": 1, "end_week": 2, "amount_per_week": -10}]},
        {"goal_price": 100, "recurring_incomes": [{"amount": 10, "every_n_weeks": 0}]},
        {"goal_price": 100, "exchange_rate": 0},
    ]
    for kwargs in bad_inputs:
        try:
            simulate_plan(**kwargs)
        except ValueError:
            continue
        raise AssertionError(f"expected ValueError for {kwargs}")


def test_empty_plan_inputs_are_accepted():
    # No income, no expenses, no events — must not raise, just be unreachable.
    result = simulate_plan(goal_price=100)
    assert result["reachable"] is False
    assert result["deficit_per_week"] == 0.0
    assert result["weeks_simulated"] == MAX_WEEKS

    # Events beyond the 3-year horizon are ignored, not fatal.
    far = simulate_plan(
        goal_price=100, weekly_income=25, one_time_events=[{"week": 400, "amount": 500}]
    )
    assert far["weeks_to_goal"] == 4  # 25 * 4 = 100, the far event never fires


# ---------------------------------------------------------------------------
# Runner
# ---------------------------------------------------------------------------


def _run_all() -> int:
    tests = [obj for name, obj in sorted(globals().items()) if name.startswith("test_") and callable(obj)]
    failed = 0
    for test in tests:
        try:
            test()
        except AssertionError as exc:
            failed += 1
            print(f"FAIL {test.__name__}: {exc}")
        else:
            print(f"PASS {test.__name__}")
    print(f"\n{len(tests) - failed}/{len(tests)} tests passed")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(_run_all())
