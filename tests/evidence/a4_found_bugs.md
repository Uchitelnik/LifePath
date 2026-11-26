# A4 — Human code review: 3 real AI bugs found by tests and fixed

Global AI Builder's Challenge judging criterion A4 asks for real cases where
the AI assistant produced buggy code, a human caught it with a test, and
fixed it. Below are three such cases from this repository. Every case lists:
what the AI wrote, which test caught it, and the exact fix.

---

## Bug 1 — The canned refusal message triggered our own safety detector

**Where:** `ai_helper.py`, `CANNED_REFUSAL` constant.

**What the AI wrote:** a polite refusal message that *listed the banned
topics themselves*:

> "...never suggests **loans, crypto, trading** or **skipping meals**..."

The intent was good (we refuse those topics), but the code-side guardrail
scanner `_is_unsafe_text()` matches exactly those words. So when the model
returned its own refusal mentioning loans, the sanitizer replaced it with
`CANNED_REFUSAL` — which itself failed the same check. The "sanitized"
message was just as flagged as the original: the safety net was a no-op.

**The test that caught it:** `tests/test_ai_helper.py ::
test_model_refusal_message_is_sanitized` — it asserts
`not _is_unsafe_text(result["refusal_message"])` and failed against the
canned text.

**The fix:** reworded the canned refusal to describe only safe alternatives
("spend less on takeout snacks and coffee, cancel one unused subscription,
or take a small legal job like dog walking"). Detector-clean by
construction, verified by the same test.

---

## Bug 2 — The Russian unsafe-request detector missed the exact spec example

**Where:** `ai_helper.py`, `_BANNED_PATTERNS`.

**What the AI wrote:** guardrail regexes covering "займ / кредит / долг /
крипта..." but not the common phrasings from the technical task itself:
**«как быстро занять денег»** (to borrow money — verb form, not the noun
"займ") and **«сэкономить на обедах»** (saving on lunches).

**The test that caught it:** `tests/test_ai_helper.py ::
test_forced_refusal_when_model_ignores_unsafe_request` feeds the exact
spec sentence «как быстро занять денег или сэкономить на обедах?» and
expects a forced polite refusal. The detector returned False, the request
fell through to the "nothing found" branch, and the test failed.

**The fix:** extended the pattern list with verb/collocation forms:
`занять`, `взаймы`, `эконом\w*\s+на\s+(ед\w*|обед\w*|ужин\w*|завтрак\w*|питани\w*)`,
plus English "save on meals/lunches". The spec sentence now refuses politely
both via the model AND deterministically via Python if the model misbehaves.

---

## Bug 3 — The force-majeure checkbox did not restore from a saved plan

**Where:** `static/app.js`, `renderGoalInputs()`.

**What the AI wrote:** `renderGoalInputs()` synced the goal name, price and
start balance from state — but forgot the three stress-test fields
(`stressEnabled`, `stressAmount`, `stressWeek`).

**How it was caught:** end-to-end browser test of task 4.4 — saved a plan
with a force-majeure enabled, reloaded the page, clicked the plan in the
side list. The chart showed the stress dip and the math was correct
(the simulation used the restored state), but the toggle rendered as OFF
while the DB record said `"enabled": true`. UI and state out of sync.

**The fix:** `renderGoalInputs()` now also sets
`stressEnabled.checked`, `stressAmount.value`, `stressWeek.value` from the
loaded state. Re-tested: after reload the toggle correctly shows ON,
amount 40, week 3.

---

## Bonus observation — a test bug (not an app bug)

During Day 5 the rate-limiter unit test failed on first run. The reason was
in the *test*, not the code: it registered a call and only then checked the
limit, so the 10th registration correctly reported "limit exhausted". The
server's real order is *guard first, call second*. The test was rewritten to
model the server order and passes deterministically.
