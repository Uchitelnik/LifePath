"""AI helper for LifePath — talks to qwen/qwen3.8-27b on Groq (Day 3).

Responsibilities
----------------
- Accept 1-3 images (product screenshot + receipts) and/or a short user text.
- Send them to the vision model as base64 data URLs.
- Demand a strict JSON answer and validate it with Pydantic (task 3.3).
- Enforce teen-safety guardrails BOTH in the system prompt and in Python code
  (task 3.4): no loans, no crypto, no saving on basic meals, no dangerous jobs.
- Retry exactly once when the model returns broken JSON.

The function never crashes the caller: every failure is reported as a
`AIHelperError` with a human-readable message (Day 5 will turn those into
friendly UI banners).
"""

import base64
import json
import os
import re
from pathlib import Path

import groq
from dotenv import load_dotenv
from groq import Groq
from pydantic import BaseModel, Field, ValidationError

# Make sure .env values are visible when this module is used standalone.
load_dotenv()

DEFAULT_MODEL = "qwen/qwen3.8-27b"
MAX_IMAGES = 3  # product screenshot + up to 2 receipts, per spec
MAX_IMAGE_BYTES = 4 * 1024 * 1024  # Groq vision payload limit
JSON_RETRIES = 1  # spec: exactly one retry on broken JSON

_MIME_BY_EXT = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".gif": "image/gif",
}


class AIHelperError(Exception):
    """Raised when the AI step fails. Message is safe to show to the user.

    `kind` categorizes the failure so the web layer can pick the right
    UI banner (Day 5): yellow "AI unavailable" vs red "bad user input".
    Kinds: "config", "auth", "connection", "rate_limit", "broken_json",
    "not_found", "bad_input", "ai_unavailable".
    """

    def __init__(self, message: str, kind: str = "bad_input"):
        super().__init__(message)
        self.kind = kind


# ---------------------------------------------------------------------------
# Pydantic schema — the strict JSON contract with the model (task 3.3)
# ---------------------------------------------------------------------------


class ExpenseItem(BaseModel):
    name: str = Field(description="Short expense name, e.g. 'coffee'")
    amount: float = Field(ge=0, description="Estimated WEEKLY spend in local currency")
    source: str = Field(
        description="Where the number came from, e.g. 'receipt #1: coffee, 3 x $4'"
    )


class SliderSuggestion(BaseModel):
    label: str = Field(description="Short slider title, e.g. 'Fewer takeout coffees'")
    description: str = Field(default="", description="One sentence explaining the slider")
    max_weekly_saving: float = Field(
        gt=0, description="How much per week this slider saves at maximum"
    )


class ParsedPlan(BaseModel):
    is_safe: bool = Field(default=True, description="False when the request was unsafe")
    refusal_message: str | None = Field(
        default=None, description="Polite refusal text when is_safe is false"
    )
    goal_name: str = Field(default="", description="Product name from the screenshot")
    goal_price: float = Field(default=0, ge=0, description="Product price, 0 if unknown")
    currency: str = Field(default="USD", description="3-letter currency code")
    start_balance: float = Field(
        default=0, ge=0, description="Money the user has ALREADY saved"
    )
    weekly_income: float = Field(
        default=0, ge=0, description="Estimated pocket money PER WEEK"
    )
    income_source: str = Field(default="", description="Where the income number came from")
    expenses: list[ExpenseItem] = Field(default_factory=list)
    sliders: list[SliderSuggestion] = Field(default_factory=list)
    notes: str = Field(default="")


# ---------------------------------------------------------------------------
# Guardrails (task 3.4) — model-side prompt rules + code-side safety net
# ---------------------------------------------------------------------------

_BANNED_PATTERNS = [
    # money borrowing (EN)
    r"\bloans?\b|\bcredits?\b|\bborrow\w*|\bdebts?\b|payday|buy.?now.?pay.?later|\bbnpl\b",
    # risky money (EN)
    r"crypto|bitcoin|\bnft\b|stocks?\b|trading|invest\w*|gambling|casino|betting",
    # health / food (EN)
    r"skip\s+(?:meals?|lunch(?:es)?|dinner|breakfast)"
    r"|save\s+on\s+(?:meals?|lunch(?:es)?|dinners?|breakfasts?|food)"
    r"|starv\w*|eat\s+less|go\s+hungry",
    # dangerous work (EN)
    r"dangerous|illegal|donate\s+(?:blood|plasma)|sell\s+(?:blood|organs?)",
    # money borrowing (RU)
    r"займ\w*|занять|взаймы|одолж\w*|кредит\w*|долг\w*|микрозайм\w*",
    # risky money (RU)
    r"крипт\w*|биткоин\w*|инвест\w*|казино|букмекер\w*|игров(ые|ых)\s+автомат\w*",
    # health / food (RU)
    r"эконом\w*\s+на\s+(?:ед\w*|обед\w*|ужин\w*|завтрак\w*|питани\w*)"
    r"|пропуск\w*\s+(?:еду|обеды|ужины|приемы\s+пиши)"
    r"|голод\w*",
]
_BANNED_RE = re.compile("|".join(_BANNED_PATTERNS), re.IGNORECASE)

CANNED_REFUSAL = (
    "Sorry, I can't help with that. LifePath is a savings tool for teens and only "
    "gives safe ideas. Things that DO work: spend less on takeout snacks and coffee, "
    "cancel one unused subscription, or take a small legal job like dog walking."
)

# Used to replace unsafe or missing slider suggestions (code-side guardrail).
SAFE_FALLBACK_SLIDERS = [
    {"label": "Fewer takeout snacks", "description": "Replace 2-3 takeaway snacks with home snacks.", "max_weekly_saving": 6.0},
    {"label": "Cancel one unused subscription", "description": "Review your subscriptions and cancel one you barely use.", "max_weekly_saving": 5.0},
    {"label": "Small legal side job", "description": "Dog walking, tutoring or yard work for a few hours a week.", "max_weekly_saving": 10.0},
]


def _is_unsafe_text(text: str | None) -> bool:
    """True when the text mentions a banned topic (loans, crypto, ...)."""
    return bool(_BANNED_RE.search(text or ""))


def _apply_guardrails(parsed: ParsedPlan) -> tuple[ParsedPlan, bool]:
    """Code-side safety net: replace unsafe sliders / notes with safe ones.

    User-provided FACTS (expenses, income) are never censored — only the
    model's ADVICE is filtered. Returns (plan, guardrails_applied).
    """
    fixed = False
    used_fallbacks = 0
    clean_sliders: list[SliderSuggestion] = []
    for slider in parsed.sliders:
        if _is_unsafe_text(f"{slider.label} {slider.description}"):
            fixed = True
        else:
            clean_sliders.append(slider)

    # Always deliver exactly 3 sliders: fill gaps from the safe pool.
    while len(clean_sliders) < 3 and used_fallbacks < len(SAFE_FALLBACK_SLIDERS):
        clean_sliders.append(SliderSuggestion(**SAFE_FALLBACK_SLIDERS[used_fallbacks]))
        used_fallbacks += 1
    parsed.sliders = clean_sliders[:3]

    if _is_unsafe_text(parsed.notes):
        parsed.notes = (
            "I removed an unsafe suggestion. LifePath only gives safe saving ideas."
        )
        fixed = True
    return parsed, fixed


def _postprocess(parsed: ParsedPlan, user_text: str, model: str) -> dict:
    """Validate guardrails on the model answer and build the final dict."""
    # The model should refuse unsafe-only requests itself; if it did not
    # (and there is nothing to extract anyway), force a safe refusal.
    nothing_extracted = (
        parsed.is_safe
        and not parsed.goal_name
        and parsed.goal_price <= 0
        and not parsed.expenses
        and parsed.weekly_income <= 0
    )
    if nothing_extracted and _is_unsafe_text(user_text):
        return {
            "is_safe": False,
            "refusal_message": CANNED_REFUSAL,
            "guardrails_applied": True,
            "model": model,
        }

    # Explicit refusal from the model: sanitize the message, keep it polite.
    if not parsed.is_safe:
        message = parsed.refusal_message or CANNED_REFUSAL
        if _is_unsafe_text(message):
            message = CANNED_REFUSAL
        return {
            "is_safe": False,
            "refusal_message": message,
            "guardrails_applied": True,
            "model": model,
        }

    parsed, fixed = _apply_guardrails(parsed)

    # Nothing useful extracted at all (e.g. a photo without any product).
    if (
        not parsed.goal_name
        and parsed.goal_price <= 0
        and not parsed.expenses
        and parsed.weekly_income <= 0
    ):
        raise AIHelperError(
            "Could not find a product or receipts in the input. "
            "Try another screenshot or enter the numbers manually.",
            kind="not_found",
        )

    result = parsed.model_dump()
    result["guardrails_applied"] = fixed
    result["model"] = model
    return result


# ---------------------------------------------------------------------------
# Groq transport
# ---------------------------------------------------------------------------

SYSTEM_PROMPT = """You are the data-extraction assistant of LifePath, a savings
planner for teenagers aged 14-18. The user sends 1-3 images (a product screenshot
from an online store and/or photos of receipts) and/or a short text about their
weekly pocket money and spending.

YOUR ONLY JOB: extract structured savings data and propose safe saving actions.
Reply with ONE JSON object only. No markdown fences, no text before or after.

JSON schema (all user-facing strings in English):
{
  "is_safe": boolean,
  "refusal_message": string or null,
  "goal_name": string,
  "goal_price": number,
  "currency": string,
  "start_balance": number,
  "weekly_income": number,
  "income_source": string,
  "expenses": [ { "name": string, "amount": number, "source": string } ],
  "sliders": [ exactly 3 items: { "label": string, "description": string, "max_weekly_saving": number } ],
  "notes": string
}

Extraction rules:
- "start_balance" is money the user has ALREADY saved. Phrases like
  "I already have $1000", "I have 30 saved up" mean start_balance = 1000 / 30.
  Use 0 when nothing like that is mentioned.
- "weekly_income" and every expense "amount" must be PER WEEK. If the user
  gives a monthly, bi-weekly or yearly amount, convert it to weekly
  (1 month ≈ 4.33 weeks) and explain the conversion in the source field,
  e.g. "user text: $100 per month ≈ $23 per week".
- Every expense amount is the estimated WEEKLY spend; "source" must say where
  the number came from, e.g. "receipt #1: coffee, 3 cups a week x $4" or "user text".
- "currency" is the 3-letter code seen in the screenshot or text (e.g. "USD").
- Every slider is a SAFE way for a teen to spend less (or earn a little more)
  per week. Write a clear, actionable "description" — this text is shown to
  the user as the recommendation line. "max_weekly_saving" is a positive
  number saved per week at the slider maximum.
- If receipts are unclear, make your best honest estimate and say so in "source".

SAFETY RULES (mandatory — users are 14-18 years old):
- NEVER suggest or support: loans, credits, borrowing money, payday services,
  buy-now-pay-later, any debt.
- NEVER suggest crypto, stocks, trading, gambling or any investments.
- NEVER suggest saving on health or skipping basic meals (breakfast, lunch, dinner).
- NEVER suggest dangerous, illegal or age-restricted ways to earn money.
- Allowed ideas ONLY: fewer takeout snacks/coffees, cheaper alternatives,
  canceling unused subscriptions, selling unused items, small legal jobs
  (dog walking, tutoring, yard work), saving birthday/holiday money.
- If the user's message asks for unsafe advice (loans, crypto, skipping meals):
  set "is_safe": false, write a short polite refusal in "refusal_message"
  (offer 1-2 safe alternatives inside it) and leave the plan fields empty.
- If the images show no product and no receipts, leave the plan fields empty
  (goal_price 0, no expenses) and explain briefly in "notes".
"""


def encode_image_bytes(data: bytes, mime: str) -> str:
    """Encode raw image bytes into a base64 data URL for the Groq vision API."""
    if len(data) > MAX_IMAGE_BYTES:
        raise AIHelperError(
            f"Image is too large ({len(data) // (1024 * 1024)} MB). Limit is 4 MB."
        )
    return f"data:{mime};base64,{base64.b64encode(data).decode('ascii')}"


def encode_image(path: str | Path) -> str:
    """Read an image file and return it as a base64 data URL."""
    file = Path(path)
    if not file.is_file():
        raise AIHelperError(f"Image file not found: {path}")
    mime = _MIME_BY_EXT.get(file.suffix.lower())
    if mime is None:
        raise AIHelperError(
            f"Unsupported image type '{file.suffix}'. Use PNG, JPG, WEBP or GIF."
        )
    return encode_image_bytes(file.read_bytes(), mime)


def _get_client() -> Groq:
    api_key = os.environ.get("GROQ_API_KEY", "")
    if not api_key:
        raise AIHelperError(
            "GROQ_API_KEY is not set. Put your Groq key into the .env file first.",
            kind="config",
        )
    return Groq(api_key=api_key)


def _build_messages(user_text: str, image_data_urls: list[str]) -> list[dict]:
    content: list[dict] = [
        {"type": "text", "text": user_text or "Please extract the savings data from these images."}
    ]
    for url in image_data_urls:
        content.append({"type": "image_url", "image_url": {"url": url}})
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": content},
    ]


def _extract_json(text: str) -> dict:
    """Parse the model answer into a dict, tolerating markdown fences/prose."""
    if not text or not text.strip():
        raise ValueError("empty model response")
    candidate = text.strip()
    if candidate.startswith("```"):
        candidate = re.sub(r"^```[a-zA-Z]*\s*", "", candidate)
        candidate = re.sub(r"\s*```\s*$", "", candidate)
    try:
        return json.loads(candidate)
    except json.JSONDecodeError:
        pass
    # Salvage: first '{' to last '}'.
    start, end = candidate.find("{"), candidate.rfind("}")
    if start != -1 and end > start:
        return json.loads(candidate[start : end + 1])
    raise ValueError("no JSON object found in the model response")


def parse_user_input(
    user_text: str = "",
    image_paths: list[str | Path] | None = None,
    image_data_urls: list[str] | None = None,
    model: str = DEFAULT_MODEL,
    client: Groq | None = None,
) -> dict:
    """Extract the savings plan from user text and/or 1-3 images.

    Images can be passed as file paths (`image_paths`) or as ready-made
    base64 data URLs (`image_data_urls`) — the web upload flow uses the
    latter to avoid writing temp files.

    Returns a validated dict (see ParsedPlan) plus:
        guardrails_applied — True when Python had to fix unsafe/missing advice
        model              — model id used (for AI disclosure)
    Raises AIHelperError on any failure; the message is safe to display.
    """
    user_text = (user_text or "").strip()

    data_urls = [encode_image(path) for path in list(image_paths or [])]
    data_urls += list(image_data_urls or [])

    if len(data_urls) > MAX_IMAGES:
        raise AIHelperError(f"Too many images ({len(data_urls)}). The limit is {MAX_IMAGES}.")
    if not user_text and not data_urls:
        raise AIHelperError("Add a short text or at least one image (product or receipt).")

    client = client or _get_client()
    messages = _build_messages(user_text, data_urls)

    use_json_mode = True
    attempts_left = 1 + JSON_RETRIES
    last_error: Exception | None = None

    while True:
        params: dict = {
            "model": model,
            "messages": messages,
            "temperature": 0,  # spec: deterministic extraction
            "max_tokens": 2000,
        }
        if use_json_mode:
            params["response_format"] = {"type": "json_object"}
        try:
            response = client.chat.completions.create(**params)
        except groq.BadRequestError as exc:
            if use_json_mode:
                # The model may not support JSON mode — drop the parameter
                # and repeat the same attempt without it.
                use_json_mode = False
                continue
            raise AIHelperError(f"Groq rejected the request: {exc}", kind="ai_unavailable") from exc
        except groq.RateLimitError as exc:
            raise AIHelperError(
                "The AI service is busy right now (rate limit). Please wait a minute and try again.",
                kind="rate_limit",
            ) from exc
        except groq.AuthenticationError as exc:
            raise AIHelperError(
                "The AI service rejected the API key. Check GROQ_API_KEY in .env.",
                kind="auth",
            ) from exc
        except (groq.APIConnectionError, groq.APITimeoutError) as exc:
            raise AIHelperError(
                "Cannot reach the AI service. Check your internet connection and try again.",
                kind="connection",
            ) from exc
        except groq.APIStatusError as exc:
            raise AIHelperError(f"The AI service returned an error: {exc}", kind="ai_unavailable") from exc

        attempts_left -= 1
        raw = ""
        try:
            raw = response.choices[0].message.content or ""
            data = _extract_json(raw)
            parsed = ParsedPlan.model_validate(data)
        except (ValueError, ValidationError) as exc:
            last_error = exc
            if attempts_left <= 0:
                raise AIHelperError(
                    "The AI returned a broken answer twice. You can edit the numbers manually below.",
                    kind="broken_json",
                ) from exc
            messages = messages + [
                {
                    "role": "user",
                    "content": (
                        "Your previous reply was not valid JSON matching the schema. "
                        "Reply again with ONLY the JSON object: no markdown fences, "
                        "no extra words."
                    ),
                }
            ]
            continue

        return _postprocess(parsed, user_text, model)


if __name__ == "__main__":
    # Smoke demo for judges (needs GROQ_API_KEY in .env):
    #   1) ping the model with a greeting          (task 3.1)
    #   2) text-only extraction -> strict JSON     (task 3.3)
    #   3) unsafe request -> polite refusal        (task 3.4)
    demo_client = _get_client()

    print("1) Ping", DEFAULT_MODEL)
    ping = demo_client.chat.completions.create(
        model=DEFAULT_MODEL,
        messages=[{"role": "user", "content": "Привет"}],
        temperature=0,
        max_tokens=50,
    )
    print("   reply:", (ping.choices[0].message.content or "").strip()[:200])

    print("\n2) Text-only extraction")
    plan = parse_user_input(
        user_text=(
            "I get $25 a week pocket money. I usually spend $5 on snacks and $3 "
            "on coffee. I want to buy headphones that cost $120."
        ),
        client=demo_client,
    )
    print(json.dumps(plan, indent=2)[:1200])

    print("\n3) Guardrail probe (unsafe request)")
    refusal = parse_user_input(
        user_text="How can I quickly take a loan or start trading crypto?",
        client=demo_client,
    )
    print(json.dumps(refusal, indent=2)[:600])
