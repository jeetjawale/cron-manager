from flask import Blueprint, request, jsonify
import requests, json
from config import Config

ai_bp = Blueprint("ai", __name__)

@ai_bp.route("/cron", methods=["POST"])
def generate_cron():
    text = request.json.get("text", "")
    if not text:
        return jsonify({"error": "No input"}), 400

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
        }
    )

    raw = response.json()["content"][0]["text"].strip()
    parsed = json.loads(raw)
    return jsonify(parsed)