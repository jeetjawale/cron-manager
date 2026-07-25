import json
import logging
import requests
from config import Config

log = logging.getLogger(__name__)


def generate_cron_from_text(text: str) -> tuple[dict | None, tuple[dict, int] | None]:
    """Generates a cron expression JSON from natural language text using the Anthropic API.

    Returns (parsed_json, error_response_tuple).
    """
    if not text:
        return None, ({"error": "No input"}, 400)

    if not Config.ANTHROPIC_API_KEY:
        return None, (
            {"error": "AI cron generator not configured. Set ANTHROPIC_API_KEY in .env"},
            503,
        )

    try:
        response = requests.post(
            "https://api.anthropic.com/v1/messages",
            headers={
                "x-api-key": Config.ANTHROPIC_API_KEY,
                "anthropic-version": "2023-06-01",
                "Content-Type": "application/json",
            },
            json={
                "model": "claude-sonnet-4-20250514",
                "max_tokens": 200,
                "messages": [
                    {
                        "role": "user",
                        "content": f"""Convert this schedule description to a cron expression.
Reply ONLY with valid JSON, no markdown, no extra text:
{{"cron": "* * * * *", "explanation": "plain English explanation"}}

Input: {text}""",
                    }
                ],
            },
            timeout=15,
        )
        response.raise_for_status()
        raw = response.json()["content"][0]["text"].strip()
        parsed = json.loads(raw)
        return parsed, None
    except requests.exceptions.Timeout:
        return None, ({"error": "AI request timed out"}, 504)
    except requests.exceptions.RequestException as e:
        return None, ({"error": f"AI API error: {str(e)}"}, 502)
    except (json.JSONDecodeError, KeyError):
        return None, ({"error": "AI returned unexpected response format"}, 502)
    except Exception as e:
        return None, ({"error": f"Unexpected error: {str(e)}"}, 500)
