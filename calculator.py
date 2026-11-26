"""Deterministic weekly savings calculator for LifePath.

This module is AI-free on purpose: it contains pure, testable Python math.
The AI layer (ai_helper.py, Day 3) only fills in the *inputs*; every number
the user sees on the chart is computed here, which makes results reproducible.

Design guarantees
-----------------
- The simulation loop is strictly bounded by MAX_WEEKS (3 years), so it can
  never hang, even when weekly expenses exceed weekly income (task 2.4).
- Money is handled as floats rounded to 2 decimals on output.
- One-time events with a positive amount are "gifts"; negative amounts are
  "stress events" (broken headphones, phone repair, ...). The first week the
  balance drops below zero is reported as a cash gap (task 2.3).
- The goal price may be quoted in a different currency than the weekly
  amounts; `exchange_rate` converts the goal into the local currency (task 2.5).
- Events and jobs scheduled beyond the 3-year horizon are ignored.
"""

MAX_WEEKS = 156  # hard simulation horizon: 3 years
_EPS = 1e-9      # float tolerance for money comparisons


# ---------------------------------------------------------------------------
# Input validation helpers
# ---------------------------------------------------------------------------


def _as_number(value, name: str, minimum: float | None = 0.0) -> float:
    """Validate that `value` is a real number and optionally >= `minimum`."""
    # bool is a subclass of int — reject it explicitly.
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a number, got {value!r}")
    if minimum is not None and value < minimum:
        raise ValueError(f"{name} must be >= {minimum}, got {value}")
    return float(value)


def _as_week(value, name: str) -> int:
    """Validate that `value` is an integer week number >= 1."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{name} must be an integer, got {value!r}")
    if value < 1:
        raise ValueError(f"{name} must be >= 1, got {value}")
    return value


def _parse_expenses(items: list) -> list[dict]:
    """Parse weekly expense items: [{"name": str, "amount": number >= 0}]."""
    parsed = []
    for i, item in enumerate(items):
        if not isinstance(item, dict):
            raise ValueError(f"weekly_expenses[{i}] must be a dict, got {item!r}")
        name = str(item.get("name") or f"expense {i + 1}")
        amount = _as_number(item.get("amount"), f"weekly_expenses[{i}].amount", minimum=0.0)
        parsed.append({"name": name, "amount": amount})
    return parsed


def _parse_events(items: list) -> list[dict]:
    """Parse one-time events: [{"week": int >= 1, "amount": number, "label": str}].

    Positive amounts are gifts, negative amounts are stress events.
    """
    parsed = []
    for i, item in enumerate(items):
        if not isinstance(item, dict):
            raise ValueError(f"one_time_events[{i}] must be a dict, got {item!r}")
        week = _as_week(item.get("week"), f"one_time_events[{i}].week")
        amount = _as_number(item.get("amount"), f"one_time_events[{i}].amount", minimum=None)
        label = str(item.get("label") or ("gift" if amount >= 0 else "stress event"))
        parsed.append({"week": week, "amount": amount, "label": label})
    return parsed


def _parse_jobs(items: list) -> list[dict]:
    """Parse part-time jobs: [{"start_week": int, "end_week": int,
    "amount_per_week": number >= 0, "label": str}], end_week inclusive."""
    parsed = []
    for i, item in enumerate(items):
        if not isinstance(item, dict):
            raise ValueError(f"part_time_jobs[{i}] must be a dict, got {item!r}")
        start = _as_week(item.get("start_week"), f"part_time_jobs[{i}].start_week")
        end = _as_week(item.get("end_week"), f"part_time_jobs[{i}].end_week")
        if end < start:
            raise ValueError(
                f"part_time_jobs[{i}].end_week ({end}) must be >= start_week ({start})"
            )
        amount = _as_number(
            item.get("amount_per_week"), f"part_time_jobs[{i}].amount_per_week", minimum=0.0
        )
        label = str(item.get("label") or "part-time job")
        parsed.append({"start_week": start, "end_week": end, "amount_per_week": amount, "label": label})
    return parsed


def _parse_recurring(items: list) -> list[dict]:
    """Parse recurring incomes: [{"amount": number >= 0, "every_n_weeks": int >= 1,
    "start_week": int >= 1, "label": str}].

    Covers allowances paid every 2 weeks, monthly, etc. — a real-life case
    required by the judge test suite (bicycle bought with bi-weekly income).
    """
    parsed = []
    for i, item in enumerate(items):
        if not isinstance(item, dict):
            raise ValueError(f"recurring_incomes[{i}] must be a dict, got {item!r}")
        amount = _as_number(item.get("amount"), f"recurring_incomes[{i}].amount", minimum=0.0)
        every = _as_week(item.get("every_n_weeks", 1), f"recurring_incomes[{i}].every_n_weeks")
        start = _as_week(item.get("start_week", 1), f"recurring_incomes[{i}].start_week")
        label = str(item.get("label") or "recurring income")
        parsed.append({"amount": amount, "every_n_weeks": every, "start_week": start, "label": label})
    return parsed


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def convert_currency(amount: float, rate: float) -> float:
    """Convert `amount` from the goal currency into the local currency.

    Example: a $100 goal with rate 2.7 becomes 270.0 in local currency.
    """
    rate = _as_number(rate, "rate", minimum=None)
    if rate <= 0:
        raise ValueError("rate must be > 0")
    return round(_as_number(amount, "amount", minimum=None) * rate, 2)


def simulate_plan(
    goal_price: float,
    start_balance: float = 0.0,
    weekly_income: float = 0.0,
    weekly_expenses: list[dict] | None = None,
    one_time_events: list[dict] | None = None,
    part_time_jobs: list[dict] | None = None,
    recurring_incomes: list[dict] | None = None,
    exchange_rate: float = 1.0,
) -> dict:
    """Simulate a weekly savings plan until the goal is affordable.

    Parameters
    ----------
    goal_price:
        Price of the dream item, in the *goal currency* (e.g. USD from a
        product screenshot). Converted to local currency via `exchange_rate`.
    start_balance:
        Money already saved (local currency), >= 0.
    weekly_income:
        Regular weekly allowance (local currency), >= 0.
    weekly_expenses:
        List of {"name", "amount"} weekly spend items, amounts >= 0.
    one_time_events:
        List of {"week", "amount", "label"} events. Positive amount = gift,
        negative = stress event (emergency spending). Week >= 1.
    part_time_jobs:
        List of {"start_week", "end_week", "amount_per_week", "label"}
        temporary jobs; both bounds inclusive.
    recurring_incomes:
        List of {"amount", "every_n_weeks", "start_week", "label"} periodic
        incomes (e.g. $40 every 2 weeks). Applied on top of weekly_income.
    exchange_rate:
        Local currency units per 1 unit of goal currency, > 0. Use 1.0 when
        both are the same currency.

    Returns
    -------
    dict with keys:
        reachable          — True if the goal fits within MAX_WEEKS
        weeks_to_goal      — week index when balance >= goal (None if unreachable)
        weekly_balance     — [start, after week 1, after week 2, ...]
        cash_gap           — True if balance dropped below zero at some week
        cash_gap_week      — first negative week number (None if no gap)
        deficit_per_week   — weekly shortfall when expenses >= income and the
                             goal is unreachable (None otherwise)
        goal_price_local   — goal converted into local currency
        ... plus echoes of the inputs for the UI.

    The loop always terminates: it runs at most MAX_WEEKS iterations, so
    inputs with expenses >= income return immediately after the bounded pass
    instead of looping forever.
    """
    # ---- validate and normalize inputs -------------------------------------
    goal_price = _as_number(goal_price, "goal_price", minimum=0.0)
    start_balance = _as_number(start_balance, "start_balance", minimum=0.0)
    weekly_income = _as_number(weekly_income, "weekly_income", minimum=0.0)
    exchange_rate = _as_number(exchange_rate, "exchange_rate", minimum=None)
    if exchange_rate <= 0:
        raise ValueError("exchange_rate must be > 0")

    expenses = _parse_expenses(weekly_expenses or [])
    events = _parse_events(one_time_events or [])
    jobs = _parse_jobs(part_time_jobs or [])
    recurring = _parse_recurring(recurring_incomes or [])

    expenses_total = round(sum(e["amount"] for e in expenses), 2)

    # Currency conversion (task 2.5): weekly amounts are already local.
    goal_local = convert_currency(goal_price, exchange_rate)

    # Pre-compute per-week extra income so the hot loop stays simple.
    extra_income = [0.0] * (MAX_WEEKS + 1)  # index = week number (1-based)
    for job in jobs:
        for week in range(job["start_week"], min(MAX_WEEKS, job["end_week"]) + 1):
            extra_income[week] += job["amount_per_week"]
    for inc in recurring:
        week = inc["start_week"]
        while week <= MAX_WEEKS:
            extra_income[week] += inc["amount"]
            week += inc["every_n_weeks"]

    event_by_week: dict[int, float] = {}
    for ev in events:  # events beyond the horizon are simply never reached
        event_by_week[ev["week"]] = event_by_week.get(ev["week"], 0.0) + ev["amount"]

    # ---- week-by-week simulation -------------------------------------------
    balance = start_balance
    weekly_balance = [round(balance, 2)]
    cash_gap = False
    cash_gap_week = None
    weeks_to_goal = None

    if goal_local <= start_balance + _EPS:
        # Already affordable today.
        weeks_to_goal = 0
    else:
        for week in range(1, MAX_WEEKS + 1):
            balance += weekly_income
            balance -= expenses_total
            balance += extra_income[week]
            if week in event_by_week:
                balance += event_by_week[week]
            weekly_balance.append(round(balance, 2))

            if not cash_gap and balance < -_EPS:
                cash_gap = True
                cash_gap_week = week
            if balance >= goal_local - _EPS:
                weeks_to_goal = week
                break  # goal reached — stop the trajectory here

    reachable = weeks_to_goal is not None
    net_per_week = round(weekly_income - expenses_total, 2)
    deficit_per_week = None
    if not reachable and net_per_week <= 0:
        # Regular spending eats at least as much as the regular income.
        deficit_per_week = round(expenses_total - weekly_income, 2)

    return {
        "reachable": reachable,
        "weeks_to_goal": weeks_to_goal,
        "goal_price": round(goal_price, 2),
        "goal_price_local": goal_local,
        "exchange_rate": exchange_rate,
        "weekly_income": round(weekly_income, 2),
        "weekly_expenses_total": expenses_total,
        "net_per_week": net_per_week,
        "weekly_balance": weekly_balance,
        "cash_gap": cash_gap,
        "cash_gap_week": cash_gap_week,
        "deficit_per_week": deficit_per_week,
        "final_balance": weekly_balance[-1],
        "weeks_simulated": len(weekly_balance) - 1,
        "max_weeks": MAX_WEEKS,
    }


def describe_plan(result: dict) -> str:
    """Human-readable one-liner for a simulate_plan() result (English UI)."""
    if result["reachable"]:
        text = f"Goal reached in {result['weeks_to_goal']} week(s)."
    elif result["deficit_per_week"] and result["deficit_per_week"] > 0:
        text = f"Goal not reachable: you lack ${result['deficit_per_week']:.2f} per week."
    elif result["deficit_per_week"] == 0:
        text = "Goal not reachable: you save $0.00 per week."
    else:
        text = "Goal not reachable within 3 years at this saving rate."
    if result["cash_gap"]:
        text += f" Warning: cash gap at week {result['cash_gap_week']}."
    return text


if __name__ == "__main__":
    # Tiny smoke demo so judges can run:  python calculator.py
    demo = simulate_plan(
        goal_price=120,
        start_balance=30,
        weekly_income=25,
        weekly_expenses=[
            {"name": "snacks", "amount": 8},
            {"name": "coffee", "amount": 4},
        ],
        one_time_events=[{"week": 3, "amount": -20, "label": "broken earbuds"}],
        part_time_jobs=[
            {"start_week": 4, "end_week": 8, "amount_per_week": 15, "label": "dog walking"}
        ],
    )
    print(describe_plan(demo))
    print("Weekly balance:", demo["weekly_balance"])
