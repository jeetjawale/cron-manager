from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required   # BUG FIX: was missing — endpoint was unauthenticated
import requests, json
from config import Config

ai_bp = Blueprint("ai", __name__)

@ai_bp.route("/cron", methods=["POST"])
@jwt_required()   # BUG FIX: anyone could hit this and burn your Anthropic API key
def generate_cron():
    text = (request.json or {}).get("text", "")
    if not text:
        return jsonify({"error": "No input"}), 400

    # BUG FIX: no error handling — crashes if key missing or API down
    if not Config.ANTHROPIC_API_KEY:
        return jsonify({"error": "AI cron generator not configured. Set ANTHROPIC_API_KEY in .env"}), 503

    try:
        response = requests.post(
            "https://api.anthropic.com/v1/messages",
            headers={
                "x-api-key": Config.ANTHROPIC_API_KEY,
                "anthropic-version": "2023-06-01",
                "Content-Type": "application/json"
            },
            json={
                "model": "claude-sonnet-4-20250514",
                "max_tokens": 200,
                "messages": [{
                    "role": "user",
                    "content": f"""Convert this schedule description to a cron expression.
Reply ONLY with valid JSON, no markdown, no extra text:
{{"cron": "* * * * *", "explanation": "plain English explanation"}}

Input: {text}"""
                }]
            },
            timeout=15
        )
        response.raise_for_status()
        raw    = response.json()["content"][0]["text"].strip()
        parsed = json.loads(raw)
        return jsonify(parsed)
    except requests.exceptions.Timeout:
        return jsonify({"error": "AI request timed out"}), 504
    except requests.exceptions.RequestException as e:
        return jsonify({"error": f"AI API error: {str(e)}"}), 502
    except (json.JSONDecodeError, KeyError):
        return jsonify({"error": "AI returned unexpected response format"}), 502
    except Exception as e:
        return jsonify({"error": f"Unexpected error: {str(e)}"}), 500
