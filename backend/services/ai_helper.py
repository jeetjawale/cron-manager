import json
import logging
import re

import requests
from config import Config

log = logging.getLogger(__name__)

SYSTEM_PROMPT = """Convert this schedule description to a cron expression.
Reply ONLY with valid JSON in exact format, with no markdown codeblocks, no extra explanation:
{"cron": "* * * * *", "explanation": "plain English explanation"}"""


def _clean_json_response(raw_text: str) -> dict:
    """Strips markdown codeblocks if present and parses JSON."""
    cleaned = raw_text.strip()
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*```$", "", cleaned, flags=re.IGNORECASE)
    return json.loads(cleaned.strip())


def _call_anthropic(text: str) -> dict:
    response = requests.post(
        "https://api.anthropic.com/v1/messages",
        headers={
            "x-api-key": Config.ANTHROPIC_API_KEY,
            "anthropic-version": "2023-06-01",
            "Content-Type": "application/json",
        },
        json={
            "model": "claude-3-5-sonnet-20241022",
            "max_tokens": 200,
            "messages": [
                {
                    "role": "user",
                    "content": f"{SYSTEM_PROMPT}\n\nInput: {text}",
                }
            ],
        },
        timeout=15,
    )
    response.raise_for_status()
    raw = response.json()["content"][0]["text"]
    return _clean_json_response(raw)


def _call_openai(text: str) -> dict:
    response = requests.post(
        "https://api.openai.com/v1/chat/completions",
        headers={
            "Authorization": f"Bearer {Config.OPENAI_API_KEY}",
            "Content-Type": "application/json",
        },
        json={
            "model": "gpt-4o-mini",
            "max_tokens": 200,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": f"Input: {text}"},
            ],
        },
        timeout=15,
    )
    response.raise_for_status()
    raw = response.json()["choices"][0]["message"]["content"]
    return _clean_json_response(raw)


def _call_gemini(text: str) -> dict:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent?key={Config.GEMINI_API_KEY}"
    response = requests.post(
        url,
        headers={"Content-Type": "application/json"},
        json={
            "contents": [
                {
                    "parts": [
                        {"text": f"{SYSTEM_PROMPT}\n\nInput: {text}"}
                    ]
                }
            ],
            "generationConfig": {
                "responseMimeType": "application/json",
                "maxOutputTokens": 200,
            },
        },
        timeout=15,
    )
    response.raise_for_status()
    raw = response.json()["candidates"][0]["content"]["parts"][0]["text"]
    return _clean_json_response(raw)


def generate_cron_from_text(
    text: str, provider: str = "auto"
) -> tuple[dict | None, tuple[dict, int] | None]:
    """Generates a cron expression JSON from natural language text using OpenAI, Anthropic, or Gemini.

    Returns (parsed_json, error_response_tuple).
    """
    if not text:
        return None, ({"error": "No input"}, 400)

    selected_provider = (provider or Config.AI_PROVIDER or "auto").strip().lower()

    # Determine provider if set to auto
    if selected_provider == "auto":
        if Config.OPENAI_API_KEY:
            selected_provider = "openai"
        elif Config.ANTHROPIC_API_KEY:
            selected_provider = "anthropic"
        elif Config.GEMINI_API_KEY:
            selected_provider = "gemini"
        else:
            return None, (
                {
                    "error": "No AI provider configured. Set OPENAI_API_KEY, ANTHROPIC_API_KEY, or GEMINI_API_KEY in .env"
                },
                503,
            )

    # Validate provider key availability
    provider_handlers = {
        "openai": (Config.OPENAI_API_KEY, _call_openai, "OPENAI_API_KEY"),
        "anthropic": (Config.ANTHROPIC_API_KEY, _call_anthropic, "ANTHROPIC_API_KEY"),
        "gemini": (Config.GEMINI_API_KEY, _call_gemini, "GEMINI_API_KEY or GOOGLE_API_KEY"),
    }

    if selected_provider not in provider_handlers:
        return None, ({"error": f"Unsupported AI provider: {selected_provider}"}, 400)

    api_key, handler, env_var_name = provider_handlers[selected_provider]

    if not api_key:
        return None, (
            {"error": f"Provider '{selected_provider}' is not configured. Set {env_var_name} in .env"},
            503,
        )

    try:
        parsed = handler(text)
        parsed["provider"] = selected_provider
        return parsed, None
    except requests.exceptions.Timeout:
        return None, ({"error": f"AI request to {selected_provider} timed out"}, 504)
    except requests.exceptions.RequestException as e:
        return None, ({"error": f"AI API error ({selected_provider}): {str(e)}"}, 502)
    except (json.JSONDecodeError, KeyError, IndexError) as e:
        return None, ({"error": f"AI ({selected_provider}) returned unexpected response format: {str(e)}"}, 502)
    except Exception as e:
        return None, ({"error": f"Unexpected AI error ({selected_provider}): {str(e)}"}, 500)
