import os
import shutil

from dotenv import load_dotenv
from flask import Blueprint, jsonify


load_dotenv()

from app.services.llm_service import (
    MODEL_NAME,
    OllamaServiceError,
    ensure_ollama_ready
)


health_bp = Blueprint("health", __name__)


@health_bp.route("/health", methods=["GET"])
def health():
    ffmpeg_available = shutil.which("ffmpeg") is not None
    hf_token_configured = bool(os.getenv("HF_TOKEN"))

    services = {
        "ffmpeg": "available" if ffmpeg_available else "unavailable",
        "huggingface_token": "configured" if hf_token_configured else "missing",
        "ollama": "unknown"
    }

    try:
        ensure_ollama_ready()
        services["ollama"] = f"available ({MODEL_NAME})"
        ollama_available = True
    except OllamaServiceError:
        ollama_available = False
        services["ollama"] = "unavailable or model missing"

    ready = ffmpeg_available and hf_token_configured and ollama_available

    return jsonify({
        "status": "ready" if ready else "degraded",
        "services": services
    }), 200 if ready else 503
