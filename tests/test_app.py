"""Unit tests for the app-level AI rate limiter (Day 5, task 5.3).

Run with the project virtual environment:

    .venv\\Scripts\\python.exe tests\\test_app.py

Offline only — no Flask test client and no network are needed; the limiter
functions accept an injectable `now` so the sliding window is deterministic.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import (
    AI_RATE_LIMIT_MAX,
    AI_RATE_LIMIT_WINDOW,
    _ai_rate_limit_exceeded,
    _register_ai_call,
)

# An isolated fake user id so module-level state of other tests is untouched.
TEST_USER = 987654321


def test_limit_is_ten_per_ten_minutes_by_default():
    assert AI_RATE_LIMIT_MAX == 10
    assert AI_RATE_LIMIT_WINDOW == 600


def test_ten_calls_allowed_eleventh_blocked():
    base = 1_000_000.0
    for i in range(AI_RATE_LIMIT_MAX):
        # Server order: the guard runs BEFORE the call. With fewer than 10
        # registered calls every request is allowed.
        assert not _ai_rate_limit_exceeded(TEST_USER, now=base + i)
        _register_ai_call(TEST_USER, now=base + i)

    # After 10 registered calls the next (11th) request is politely refused.
    assert _ai_rate_limit_exceeded(TEST_USER, now=base + AI_RATE_LIMIT_MAX)


def test_window_expires_old_calls():
    base = 2_000_000.0
    for i in range(AI_RATE_LIMIT_MAX):
        _register_ai_call(TEST_USER, now=base + i)

    blocked_at = _ai_rate_limit_exceeded(TEST_USER, now=base + AI_RATE_LIMIT_MAX)
    assert blocked_at is True

    # After the window passes, the oldest call has expired -> allowed again.
    later = base + AI_RATE_LIMIT_WINDOW + 1
    assert not _ai_rate_limit_exceeded(TEST_USER, now=later)


def test_users_are_limited_independently():
    other = TEST_USER + 1
    base = 3_000_000.0
    assert not _ai_rate_limit_exceeded(other, now=base)
    _register_ai_call(other, now=base)
    # A different user is not affected by TEST_USER's exhausted budget.
    assert not _ai_rate_limit_exceeded(TEST_USER + 2, now=base)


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
