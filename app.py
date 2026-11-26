"""Flask application for LifePath.

Day 1: account registration, login/logout, protected dashboard.
Day 4: JSON API — AI parsing of screenshots/receipts, deterministic weekly
simulation (Plan A vs Plan B) and saving/loading of user plans in SQLite.
"""

import json
import os
import threading
import time
from collections import deque

from dotenv import load_dotenv
from flask import Flask, flash, jsonify, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from ai_helper import AIHelperError, encode_image_bytes, parse_user_input
from calculator import simulate_plan
from database import (
    create_user,
    delete_plan,
    get_plan_by_id,
    get_plans,
    get_user_by_username,
    init_db,
    save_plan,
)

# Load environment variables from .env before configuring the app.
load_dotenv()

app = Flask(__name__)
# In production the secret key MUST come from the environment.
app.secret_key = os.environ.get("SECRET_KEY", "dev-secret-key-change-me")

# Mime types accepted by the Groq vision endpoint.
ALLOWED_IMAGE_MIMES = {"image/png", "image/jpeg", "image/jpg", "image/webp", "image/gif"}

# --- AI rate limiter (Day 5, task 5.3) -------------------------------------
# Simple in-memory sliding window: max AI requests per user per period,
# so one user can not burn the shared Groq API key. Configurable via env.
AI_RATE_LIMIT_MAX = int(os.environ.get("AI_RATE_LIMIT_MAX", "10"))
AI_RATE_LIMIT_WINDOW = int(os.environ.get("AI_RATE_LIMIT_WINDOW", "600"))  # seconds

_ai_calls: dict[int, deque[float]] = {}
_ai_calls_lock = threading.Lock()


def _ai_rate_limit_exceeded(user_id: int, now: float | None = None) -> bool:
    """True when the user already made AI_RATE_LIMIT_MAX calls in the window."""
    now = time.monotonic() if now is None else now
    with _ai_calls_lock:
        calls = _ai_calls.setdefault(user_id, deque())
        while calls and calls[0] <= now - AI_RATE_LIMIT_WINDOW:
            calls.popleft()
        return len(calls) >= AI_RATE_LIMIT_MAX


def _register_ai_call(user_id: int, now: float | None = None) -> None:
    """Count one AI request attempt for the user."""
    now = time.monotonic() if now is None else now
    with _ai_calls_lock:
        _ai_calls.setdefault(user_id, deque()).append(now)


# ai_helper error kinds -> categories the frontend understands.
# "ai_unavailable" (yellow) vs "not_found"/"bad_input" (red) vs "rate_limited" (yellow).
_AI_ERROR_KIND_MAP = {
    "config": "ai_unavailable",
    "auth": "ai_unavailable",
    "connection": "ai_unavailable",
    "broken_json": "ai_unavailable",
    "ai_unavailable": "ai_unavailable",
    "rate_limit": "rate_limited",
    "not_found": "not_found",
    "bad_input": "bad_input",
}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def is_logged_in() -> bool:
    return "user_id" in session


def current_user() -> dict | None:
    if not is_logged_in():
        return None
    # Re-fetch from DB so the dashboard always shows the latest username.
    return get_user_by_username(session.get("username"))


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------


@app.route("/")
def index():
    """Root path redirects to the dashboard for authenticated users, else to login."""
    if is_logged_in():
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")

        # Server-side validation mirrors client-side rules.
        if not username:
            flash("Username is required.", "error")
        elif len(password) < 6:
            flash("Password must be at least 6 characters.", "error")
        elif password != confirm:
            flash("Passwords do not match.", "error")
        else:
            password_hash = generate_password_hash(password)
            user_id = create_user(username, password_hash)
            if user_id is None:
                flash("This username is already taken.", "error")
            else:
                session["user_id"] = user_id
                session["username"] = username
                flash("Account created successfully!", "success")
                return redirect(url_for("dashboard"))

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        user = get_user_by_username(username)
        if user and check_password_hash(user["password_hash"], password):
            session["user_id"] = user["id"]
            session["username"] = user["username"]
            flash("Welcome back!", "success")
            return redirect(url_for("dashboard"))

        flash("Invalid username or password.", "error")

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("login"))


@app.route("/dashboard")
def dashboard():
    """Protected page: anonymous users are redirected to login."""
    if not is_logged_in():
        flash("Please log in to view your dashboard.", "info")
        return redirect(url_for("login"))

    user = current_user()
    if user is None:
        # DB state mismatch; force re-login.
        session.clear()
        return redirect(url_for("login"))

    return render_template("dashboard.html", username=user["username"])


# ---------------------------------------------------------------------------
# JSON API (Day 4). All routes require an authenticated session.
#
# Every endpoint answers with {"ok": true, ...} or {"ok": false, "error": ...}
# so the frontend never sees a raw Flask error page.
# ---------------------------------------------------------------------------


def _api_guard() -> tuple | None:
    """Return a 401 response for anonymous API calls, else None."""
    if not is_logged_in():
        return jsonify({"ok": False, "error": "Please log in first."}), 401
    return None


def _as_float(value, name: str) -> float:
    """Strict numeric conversion for API payloads."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a number")
    return float(value)


@app.route("/api/parse", methods=["POST"])
def api_parse():
    """Analyze uploaded screenshots/receipts and/or short text via Groq."""
    guard = _api_guard()
    if guard:
        return guard

    user_text = (request.form.get("text") or "").strip()
    files = request.files.getlist("images")

    if not user_text and not files:
        return jsonify({"ok": False, "error": "Add a short text or at least one image."})

    data_urls = []
    for upload in files:
        mime = (upload.mimetype or "").lower()
        if mime not in ALLOWED_IMAGE_MIMES:
            return jsonify(
                {"ok": False, "kind": "bad_input", "error": f"Unsupported image type '{mime}'. Use PNG, JPG, WEBP or GIF."}
            )
        try:
            data_urls.append(encode_image_bytes(upload.read(), mime))
        except AIHelperError as exc:
            return jsonify({"ok": False, "kind": "bad_input", "error": str(exc)})

    # Task 5.3: max 10 AI requests per 10 minutes per user.
    user_id = session["user_id"]
    if _ai_rate_limit_exceeded(user_id):
        return jsonify(
            {
                "ok": False,
                "kind": "rate_limited",
                "error": (
                    f"You've reached the AI limit ({AI_RATE_LIMIT_MAX} requests per "
                    f"{AI_RATE_LIMIT_WINDOW // 60} minutes). Please wait a couple of minutes — "
                    "your plan is safe."
                ),
            }
        )
    _register_ai_call(user_id)

    try:
        parsed = parse_user_input(user_text=user_text, image_data_urls=data_urls)
    except AIHelperError as exc:
        # Network / quota / broken JSON / "nothing found" — show a friendly
        # categorized message and keep the currently open plan intact.
        return jsonify(
            {
                "ok": False,
                "kind": _AI_ERROR_KIND_MAP.get(exc.kind, "ai_unavailable"),
                "error": str(exc),
            }
        )

    if not parsed.get("is_safe", True):
        # Guardrail refusal: polite, safe, still not a crash.
        return jsonify(
            {
                "ok": False,
                "kind": "refusal",
                "refusal": True,
                "error": parsed.get("refusal_message", ""),
            }
        )

    return jsonify({"ok": True, "plan": parsed})


@app.route("/api/simulate", methods=["POST"])
def api_simulate():
    """Run the deterministic calculator for Plan A (as-is) and Plan B (sliders + stress)."""
    guard = _api_guard()
    if guard:
        return guard

    data = request.get_json(silent=True) or {}
    try:
        goal_price = _as_float(data.get("goal_price", 0), "goal_price")
        start_balance = _as_float(data.get("start_balance", 0), "start_balance")
        weekly_income = _as_float(data.get("weekly_income", 0), "weekly_income")
        exchange_rate = _as_float(data.get("exchange_rate", 1), "exchange_rate")

        expenses = []
        for i, item in enumerate(data.get("expenses") or []):
            expenses.append(
                {
                    "name": str(item.get("name") or f"expense {i + 1}"),
                    "amount": _as_float(item.get("amount", 0), f"expense[{i}].amount"),
                }
            )

        # Sliders add to the weekly saving rate (cut spending or earn extra).
        savings = 0.0
        for i, slider in enumerate(data.get("sliders") or []):
            position = _as_float(slider.get("position", 0), f"slider[{i}].position")
            max_saving = _as_float(slider.get("max_weekly_saving", 0), f"slider[{i}].max_weekly_saving")
            savings += max(0.0, min(100.0, position)) / 100.0 * max(0.0, max_saving)

        stress = data.get("stress") or {}
        stress_events = []
        if stress.get("enabled"):
            stress_events.append(
                {
                    "week": int(_as_float(stress.get("week", 1), "stress.week")),
                    "amount": -abs(_as_float(stress.get("amount", 0), "stress.amount")),
                    "label": "force majeure",
                }
            )

        plan_a = simulate_plan(
            goal_price=goal_price,
            start_balance=start_balance,
            weekly_income=weekly_income,
            weekly_expenses=expenses,
            exchange_rate=exchange_rate,
        )
        plan_b = simulate_plan(
            goal_price=goal_price,
            start_balance=start_balance,
            weekly_income=weekly_income + savings,
            weekly_expenses=expenses,
            one_time_events=stress_events,
            exchange_rate=exchange_rate,
        )
    except ValueError as exc:
        return jsonify({"ok": False, "error": f"Invalid numbers: {exc}"})

    def _trim(result: dict) -> dict:
        return {
            "reachable": result["reachable"],
            "weeks_to_goal": result["weeks_to_goal"],
            "weekly_balance": result["weekly_balance"],
            "cash_gap": result["cash_gap"],
            "cash_gap_week": result["cash_gap_week"],
            "deficit_per_week": result["deficit_per_week"],
            "goal_price_local": result["goal_price_local"],
            "final_balance": result["final_balance"],
        }

    return jsonify(
        {
            "ok": True,
            "plan_a": _trim(plan_a),
            "plan_b": _trim(plan_b),
            "savings_per_week": round(savings, 2),
        }
    )


@app.route("/api/plans", methods=["GET", "POST"])
def api_plans():
    """List saved plans / save the current plan for the logged-in user."""
    guard = _api_guard()
    if guard:
        return guard
    user_id = session["user_id"]

    if request.method == "GET":
        plans = get_plans(user_id)
        return jsonify(
            {
                "ok": True,
                "plans": [
                    {"id": p["id"], "title": p["title"], "created_at": p["created_at"]}
                    for p in plans
                ],
            }
        )

    data = request.get_json(silent=True) or {}
    title = str(data.get("title") or "").strip()
    plan = data.get("plan")
    if not title:
        return jsonify({"ok": False, "error": "Give your plan a title first."})
    if not isinstance(plan, dict):
        return jsonify({"ok": False, "error": "Nothing to save yet."})

    plan_id = save_plan(user_id, title, json.dumps(plan))
    return jsonify({"ok": True, "id": plan_id})


@app.route("/api/plans/<int:plan_id>", methods=["GET", "DELETE"])
def api_plan_detail(plan_id: int):
    """Load or delete one saved plan (ownership checked)."""
    guard = _api_guard()
    if guard:
        return guard

    plan = get_plan_by_id(plan_id)
    if plan is None or plan["user_id"] != session["user_id"]:
        return jsonify({"ok": False, "error": "Plan not found."})

    if request.method == "DELETE":
        delete_plan(plan_id)
        return jsonify({"ok": True})

    return jsonify(
        {
            "ok": True,
            "title": plan["title"],
            "plan": json.loads(plan["plan_json"]),
            "created_at": plan["created_at"],
        }
    )


# ---------------------------------------------------------------------------
# Bootstrap
# ---------------------------------------------------------------------------


if __name__ == "__main__":
    init_db()
    app.run(host="127.0.0.1", port=5000, debug=True)
