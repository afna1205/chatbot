import json
import re
import os
import anthropic
from dotenv import load_dotenv
from prompt import STRATEGY_EXTRACTION_PROMPT

load_dotenv()

client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))


def clean_json_response(raw: str) -> str:
    """Aggressively strip all markdown and extract pure JSON."""
    # Remove ```json fences
    raw = re.sub(r"```(?:json)?", "", raw, flags=re.IGNORECASE)
    raw = raw.replace("```", "").strip()

    # Find outermost { ... }
    start = raw.find("{")
    end = raw.rfind("}") + 1
    if start != -1 and end > start:
        return raw[start:end]
    return raw


def generate_strategy(data: dict) -> dict:
    history = data.get("full_session_log", "")
    prompt = STRATEGY_EXTRACTION_PROMPT.format(conversation_history=history)

    # ── Step 1: Ask Claude to produce JSON ──────────────────────────
    try:
        response = client.messages.create(
            model="claude-haiku-4-5-20251001",
            max_tokens=1200,
            system=(
                "You are a JSON generation machine for a video content research agent.\n"
                "RULES:\n"
                "1. Output ONLY a single valid JSON object.\n"
                "2. Do NOT use markdown code fences (no backticks).\n"
                "3. Do NOT add any text, explanation, or commentary before or after the JSON.\n"
                "4. Start your response with { and end with }.\n"
                "5. All string values must be properly escaped."
            ),
            messages=[
                {"role": "user", "content": prompt}
            ]
        )

        raw = response.content[0].text
        print(f"\n[DEBUG] Raw strategy response (first 300 chars):\n{raw[:300]}\n")

    except anthropic.APIError as e:
        print(f"[ERROR] Anthropic API error: {e}")
        return {"error": f"API error: {str(e)}"}

    # ── Step 2: Clean and parse ──────────────────────────────────────
    cleaned = clean_json_response(raw)
    print(f"[DEBUG] Cleaned JSON (first 300 chars):\n{cleaned[:300]}\n")

    try:
        return json.loads(cleaned)

    except json.JSONDecodeError as e:
        print(f"[ERROR] JSON parse failed at position {e.pos}: {e.msg}")
        print(f"[DEBUG] Full cleaned output:\n{cleaned}\n")

        # ── Step 3: Ask Claude to fix its own broken JSON ────────────
        print("[INFO] Attempting self-repair...")
        try:
            fix_response = client.messages.create(
                model="claude-haiku-4-5-20251001",
                max_tokens=1200,
                system=(
                    "You are a JSON repair specialist.\n"
                    "You will receive broken or incomplete JSON.\n"
                    "Fix it and return ONLY the valid, complete JSON object.\n"
                    "No markdown. No backticks. No explanation. Start with { end with }."
                ),
                messages=[
                    {
                        "role": "user",
                        "content": (
                            f"This JSON is broken or incomplete. Fix it completely:\n\n{cleaned}"
                        )
                    }
                ]
            )

            fixed_raw = fix_response.content[0].text
            fixed_cleaned = clean_json_response(fixed_raw)
            print(f"[DEBUG] Repaired JSON (first 300 chars):\n{fixed_cleaned[:300]}\n")
            return json.loads(fixed_cleaned)

        except Exception as repair_error:
            print(f"[ERROR] Self-repair also failed: {repair_error}")
            return {
                "error": "Strategy generation failed even after repair attempt.",
                "hint": "Check your terminal for [DEBUG] logs to see what the model returned.",
                "raw_output": raw[:500]
            }