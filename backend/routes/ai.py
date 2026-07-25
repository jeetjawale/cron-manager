from flask import Blueprint, jsonify, request
from services.ai_helper import generate_cron_from_text
from services.auth_helpers import auth_required

ai_bp = Blueprint("ai", __name__)


@ai_bp.route("/cron", methods=["POST"])
@auth_required()
def generate_cron():
    text = (request.json or {}).get("text", "")
    parsed, error = generate_cron_from_text(text)
    if error:
        return jsonify(error[0]), error[1]
    return jsonify(parsed)
