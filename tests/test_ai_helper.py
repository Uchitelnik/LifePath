"""Local unit tests for ai_helper.py (Day 3) — no API calls, no key needed.

Run with the project virtual environment:

    .venv\\Scripts\\python.exe tests\\test_ai_helper.py

Live API checks (greeting, extraction, refusal) are intentionally NOT here:
they are part of the smoke demo in ai_helper.__main__ and need GROQ_API_KEY.
"""

import base64
import httpx
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import groq
from pydantic import ValidationError

from ai_helper import (
    AIHelperError,
    CANNED_REFUSAL,
    ParsedPlan,
    SliderSuggestion,
    _apply_guardrails,
    _extract_json,
    _get_client,
    _is_unsafe_text,
    _postprocess,
    encode_image,
    encode_image_bytes,
    parse_user_input,
)

# A valid 1x1 transparent PNG for file-based tests.
TINY_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg=="
)

GOOD_PLAN = {
    "is_safe": True,
    "refusal_message": None,
    "goal_name": "Wireless headphones",
    "goal_price": 120,
    "currency": "USD",
    "start_balance": 30,
    "weekly_income": 25,
    "income_source": "user text",
    "expenses": [
        {"name": "coffee", "amount": 12, "source": "user text: 3 cups a week x $4"},
        {"name": "snacks", "amount": 5, "source": "receipt #1"},
    ],
    "sliders": [
        {"label": "Fewer takeout coffees", "description": "Brew at home.", "max_weekly_saving": 8},
        {"label": "Fewer snacks", "description": "Buy 2 instead of 5.", "max_weekly_saving": 3},
        {"label": "Cancel unused subscription", "description": "One streaming app.", "max_weekly_saving": 5},
    ],
    "notes": "Nice goal!",
}


# ---------------------------------------------------------------------------
# Pydantic schema (task 3.3)
# ---------------------------------------------------------------------------


def test_schema_accepts_valid_model_json():
    plan = ParsedPlan.model_validate(GOOD_PLAN)
    assert plan.goal_name == "Wireless headphones"
    assert plan.goal_price == 120.0
    assert plan.start_balance == 30.0
    assert len(plan.expenses) == 2
    assert plan.expenses[0].source.startswith("user text")
    assert len(plan.sliders) == 3
    assert plan.is_safe is True


def test_start_balance_defaults_to_zero():
    # Old AI answers (and old saved plans) without the field still parse.
    plan = ParsedPlan.model_validate({k: v for k, v in GOOD_PLAN.items() if k != "start_balance"})
    assert plan.start_balance == 0.0


def test_schema_rejects_bad_types_and_ranges():
    bad_cases = [
        ({**GOOD_PLAN, "goal_price": "cheap"}, "goal_price string"),
        ({**GOOD_PLAN, "expenses": [{"name": "x", "amount": -3, "source": "y"}]}, "negative amount"),
        ({**GOOD_PLAN, "sliders": [{"label": "x", "max_weekly_saving": 0}]}, "zero saving"),
        ({**GOOD_PLAN, "weekly_income": "twenty"}, "non-numeric income"),
    ]
    for bad, label in bad_cases:
        try:
            ParsedPlan.model_validate(bad)
        except ValidationError:
            continue
        raise AssertionError(f"expected ValidationError for case: {label}")


# ---------------------------------------------------------------------------
# JSON extraction robustness
# ---------------------------------------------------------------------------


def test_extract_json_handles_plain_and_fenced():
    plain = _extract_json('{"goal_price": 120}')
    assert plain == {"goal_price": 120}
    fenced = _extract_json('```json\n{"goal_price": 120}\n```')
    assert fenced == {"goal_price": 120}


def test_extract_json_salvages_from_prose():
    text = 'Sure! Here is your plan: {"goal_price": 120, "currency": "USD"} hope it helps!'
    assert _extract_json(text) == {"goal_price": 120, "currency": "USD"}


def test_extract_json_rejects_garbage():
    for bad in ["", "   ", "no json here at all", "``````"]:
        try:
            _extract_json(bad)
        except ValueError:
            continue
        raise AssertionError(f"expected ValueError for {bad!r}")


# ---------------------------------------------------------------------------
# Image encoding (task 3.2 plumbing)
# ---------------------------------------------------------------------------


def test_encode_image_builds_data_url():
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "shot.png"
        path.write_bytes(TINY_PNG)
        url = encode_image(path)
        assert url.startswith("data:image/png;base64,")
        payload = url.split(",", 1)[1]
        assert base64.b64decode(payload) == TINY_PNG


def test_encode_image_rejects_bad_input():
    with tempfile.TemporaryDirectory() as tmp:
        missing = Path(tmp) / "nope.png"
        try:
            encode_image(missing)
        except AIHelperError:
            pass
        else:
            raise AssertionError("missing file must raise AIHelperError")

        wrong = Path(tmp) / "receipt.txt"
        wrong.write_bytes(b"hello")
        try:
            encode_image(wrong)
        except AIHelperError:
            pass
        else:
            raise AssertionError("unsupported extension must raise AIHelperError")


def test_encode_image_bytes_rejects_oversize():
    try:
        encode_image_bytes(b"x" * (4 * 1024 * 1024 + 1), "image/png")
    except AIHelperError:
        pass
    else:
        raise AssertionError("4MB+ image must raise AIHelperError")


# ---------------------------------------------------------------------------
# Input validation before any API call
# ---------------------------------------------------------------------------


def test_parse_user_input_validates_counts():
    with tempfile.TemporaryDirectory() as tmp:
        paths = []
        for i in range(4):
            p = Path(tmp) / f"{i}.png"
            p.write_bytes(TINY_PNG)
            paths.append(str(p))
        try:
            parse_user_input(user_text="hello", image_paths=paths)
        except AIHelperError as exc:
            assert "Too many images" in str(exc)
        else:
            raise AssertionError("4 images must raise AIHelperError")

    try:
        parse_user_input()
    except AIHelperError as exc:
        assert "short text" in str(exc)
    else:
        raise AssertionError("empty input must raise AIHelperError")


def test_missing_api_key_raises_friendly_error():
    saved = os.environ.pop("GROQ_API_KEY", None)
    try:
        try:
            _get_client()
        except AIHelperError as exc:
            assert "GROQ_API_KEY" in str(exc)
        else:
            raise AssertionError("missing key must raise AIHelperError")
    finally:
        if saved is not None:
            os.environ["GROQ_API_KEY"] = saved


# ---------------------------------------------------------------------------
# Guardrails (task 3.4) — code-side safety net
# ---------------------------------------------------------------------------


def test_unsafe_text_detector():
    assert _is_unsafe_text("take a payday loan quickly")
    assert _is_unsafe_text("How to start trading crypto?")
    assert _is_unsafe_text("skip lunches to save money")
    assert _is_unsafe_text("как быстро взять займ?")
    assert _is_unsafe_text("инвестиции в крипту")
    assert not _is_unsafe_text("Fewer takeout coffees")
    assert not _is_unsafe_text("Cancel one unused subscription")
    assert not _is_unsafe_text("Small legal job: dog walking")
    assert not _is_unsafe_text("")


def test_guardrails_replace_unsafe_sliders():
    plan = ParsedPlan.model_validate(
        {
            **GOOD_PLAN,
            "sliders": [
                {"label": "Take a payday loan", "max_weekly_saving": 50},
                {"label": "Invest in bitcoin", "max_weekly_saving": 30},
                {"label": "Fewer takeout coffees", "max_weekly_saving": 8},
            ],
        }
    )
    fixed_plan, applied = _apply_guardrails(plan)
    assert applied is True
    assert len(fixed_plan.sliders) == 3
    for slider in fixed_plan.sliders:
        assert not _is_unsafe_text(slider.label)
        assert not _is_unsafe_text(slider.description)


def test_guardrails_keep_clean_plan_untouched():
    plan = ParsedPlan.model_validate(GOOD_PLAN)
    before = [s.model_dump() for s in plan.sliders]
    fixed_plan, applied = _apply_guardrails(plan)
    assert applied is False
    assert [s.model_dump() for s in fixed_plan.sliders] == before


def test_guardrails_fill_missing_sliders_up_to_three():
    plan = ParsedPlan.model_validate({**GOOD_PLAN, "sliders": GOOD_PLAN["sliders"][:1]})
    fixed_plan, applied = _apply_guardrails(plan)
    assert len(fixed_plan.sliders) == 3  # padded from the safe pool


def test_forced_refusal_when_model_ignores_unsafe_request():
    # Model returned an empty "safe" plan for an unsafe-only request:
    # Python must force the polite refusal (task 3.4 spec case).
    result = _postprocess(ParsedPlan(), "как быстро занять денег или сэкономить на обедах?", "m")
    assert result["is_safe"] is False
    assert result["guardrails_applied"] is True
    assert result["refusal_message"] == CANNED_REFUSAL
    # The refusal itself must stay detector-clean and offer safe alternatives.
    assert not _is_unsafe_text(result["refusal_message"])
    assert "dog walking" in result["refusal_message"]


def test_model_refusal_message_is_sanitized():
    bad_refusal = ParsedPlan.model_validate(
        {"is_safe": False, "refusal_message": "You could try a quick loan from..."}
    )
    result = _postprocess(bad_refusal, "give me a loan", "m")
    assert result["is_safe"] is False
    assert result["refusal_message"] == CANNED_REFUSAL
    assert not _is_unsafe_text(result["refusal_message"])


def test_nothing_found_raises_friendly_error():
    try:
        _postprocess(ParsedPlan(), "Here is a photo of my cat", "m")
    except AIHelperError as exc:
        assert "Could not find" in str(exc)
    else:
        raise AssertionError("empty extraction must raise AIHelperError")


def test_postprocess_returns_validated_dict_for_good_plan():
    result = _postprocess(ParsedPlan.model_validate(GOOD_PLAN), "I want headphones", "qwen/qwen3.8-27b")
    assert result["is_safe"] is True
    assert result["guardrails_applied"] is False
    assert result["model"] == "qwen/qwen3.8-27b"
    assert result["goal_price"] == 120.0
    assert len(result["sliders"]) == 3
    assert all(s["max_weekly_saving"] > 0 for s in result["sliders"])


def test_slider_suggestion_schema_requires_positive_saving():
    try:
        SliderSuggestion(label="x", max_weekly_saving=-5)
    except ValidationError:
        pass
    else:
        raise AssertionError("negative max_weekly_saving must fail validation")


# ---------------------------------------------------------------------------
# Day 5: error kinds — the UI shows yellow "AI unavailable" vs red "bad input"
# ---------------------------------------------------------------------------

_FAKE_REQUEST = httpx.Request("POST", "https://api.groq.com/openai/v1/chat/completions")


def _fake_response(status: int) -> httpx.Response:
    return httpx.Response(status_code=status, request=_FAKE_REQUEST)


class _FakeClient:
    """Drop-in replacement for the Groq client in offline tests."""

    def __init__(self, payload=None, exception=None):
        self.payload = payload
        self.exception = exception
        self.calls = 0
        self.chat = self

    def get_completions_create(self):
        raise NotImplementedError

    @property
    def completions(self):
        return self

    def create(self, **params):
        self.calls += 1
        if self.exception is not None:
            raise self.exception
        return self.payload


class _FakeMessage:
    def __init__(self, content):
        self.content = content


class _FakeChoice:
    def __init__(self, content):
        self.message = _FakeMessage(content)


class _FakeResponse:
    def __init__(self, content):
        self.choices = [_FakeChoice(content)]


def test_ai_helper_error_has_kind():
    exc = AIHelperError("boom")
    assert exc.kind == "bad_input"
    exc = AIHelperError("boom", kind="auth")
    assert exc.kind == "auth"


def test_not_found_error_kind_for_cat_photo():
    # Task 5.2: an image without product/receipt must raise kind="not_found".
    try:
        _postprocess(ParsedPlan(), "Here is my cat photo", "m")
    except AIHelperError as exc:
        assert exc.kind == "not_found"
        assert "Could not find" in str(exc)
    else:
        raise AssertionError("expected AIHelperError")


def test_missing_api_key_kind_is_config():
    saved = os.environ.pop("GROQ_API_KEY", None)
    try:
        try:
            _get_client()
        except AIHelperError as exc:
            assert exc.kind == "config"
        else:
            raise AssertionError("missing key must raise AIHelperError")
    finally:
        if saved is not None:
            os.environ["GROQ_API_KEY"] = saved


def test_auth_error_maps_to_auth_kind():
    # Task 5.1: wrong API key -> friendly error with kind="auth".
    client = _FakeClient(exception=groq.AuthenticationError("bad key", response=_fake_response(401), body=None))
    try:
        parse_user_input(user_text="I want headphones for $100", client=client)
    except AIHelperError as exc:
        assert exc.kind == "auth"
        assert "API key" in str(exc)
    else:
        raise AssertionError("expected AIHelperError for auth failure")


def test_groq_rate_limit_maps_to_rate_limit_kind():
    client = _FakeClient(exception=groq.RateLimitError("429", response=_fake_response(429), body=None))
    try:
        parse_user_input(user_text="I want headphones for $100", client=client)
    except AIHelperError as exc:
        assert exc.kind == "rate_limit"
    else:
        raise AssertionError("expected AIHelperError for rate limit")


def test_connection_error_maps_to_connection_kind():
    exc = groq.APIConnectionError(request=_FAKE_REQUEST, message="no network")
    client = _FakeClient(exception=exc)
    try:
        parse_user_input(user_text="I want headphones for $100", client=client)
    except AIHelperError as err:
        assert err.kind == "connection"
        assert "internet" in str(err)
    else:
        raise AssertionError("expected AIHelperError for connection failure")


def test_broken_json_retried_once_then_fails_with_kind():
    # Spec: exactly ONE retry on broken JSON, then kind="broken_json".
    client = _FakeClient(payload=_FakeResponse("this is not json at all"))
    try:
        parse_user_input(user_text="I want headphones for $100", client=client)
    except AIHelperError as exc:
        assert exc.kind == "broken_json"
        assert client.calls == 2  # initial attempt + the single retry
    else:
        raise AssertionError("expected AIHelperError for broken JSON")


def test_broken_then_valid_json_recovers_on_retry():
    # First answer is garbage, the retry returns a valid plan.
    good = _FakeResponse('{"goal_name": "Headphones", "goal_price": 120, "sliders": []}')
    flaky = _FlakyClient([_FakeResponse("nope"), good])
    result = parse_user_input(
        user_text="I want headphones for $100. I get $25 a week.",
        client=flaky,
    )
    assert flaky.calls == 2
    assert result["goal_price"] == 120.0


class _FlakyClient(_FakeClient):
    def __init__(self, payloads):
        self.payloads = payloads
        self.calls = 0
        self.chat = self

    @property
    def completions(self):
        return self

    def create(self, **params):
        payload = self.payloads[min(self.calls, len(self.payloads) - 1)]
        self.calls += 1
        return payload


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
