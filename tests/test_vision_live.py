"""LIVE vision test for task 3.2 — requires GROQ_API_KEY and the fixture.

Unlike test_ai_helper.py / test_calculator.py this file talks to the real
Groq API, so run it only when .env has a valid key:

    .venv\\Scripts\\python.exe tests\\test_vision_live.py

Skips gracefully (exit code 0) when the key or the fixture is missing.
"""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

FIXTURE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures", "headphones_screenshot.png")


def main() -> int:
    if not os.environ.get("GROQ_API_KEY"):
        # .env is loaded by ai_helper itself, so import first, then re-check.
        from dotenv import load_dotenv

        load_dotenv()
        if not os.environ.get("GROQ_API_KEY"):
            print("SKIP: GROQ_API_KEY is not set in the environment or .env")
            return 0
    if not os.path.isfile(FIXTURE):
        print("SKIP: fixture missing — run tests/fixtures/make_headphones_png.py first")
        return 0

    from ai_helper import parse_user_input

    result = parse_user_input(
        user_text="I want to buy this. I get $25 a week and spend about $8 on snacks.",
        image_paths=[FIXTURE],
    )
    print(json.dumps(result, indent=2))

    # Spec check for 3.2: the model must name the product and the price.
    assert result["is_safe"] is True, "expected a safe extraction"
    assert "headphon" in result["goal_name"].lower(), f"wrong goal_name: {result['goal_name']}"
    assert abs(result["goal_price"] - 120.0) < 1.0, f"wrong price: {result['goal_price']}"
    assert result["currency"] == "USD"
    assert len(result["sliders"]) == 3
    print("\n3.2 LIVE CHECK PASSED: product and price recognized correctly")
    return 0


if __name__ == "__main__":
    sys.exit(main())
