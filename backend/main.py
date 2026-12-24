import os

from dotenv import load_dotenv
from flask import Flask
from flask_cors import CORS

from app.database import configure_database, db
from app.routes.health import health_bp
from app.routes.meetings import meetings_bp
from app.routes.transcription import transcription_bp


load_dotenv()

app = Flask(__name__, instance_relative_config=True)

cors_origins = os.getenv(
    "CORS_ORIGINS",
    "http://localhost:5173,http://127.0.0.1:5173,http://localhost:5174,http://127.0.0.1:5174"
)
CORS(app, resources={r"/*": {"origins": [origin.strip() for origin in cors_origins.split(",") if origin.strip()]}})

configure_database(app)

app.register_blueprint(transcription_bp)
app.register_blueprint(meetings_bp)
app.register_blueprint(health_bp)

with app.app_context():
    from app.models import transcription  # noqa: F401
    db.create_all()


@app.route("/")
def home():
    return {
        "message": "Speech Transcription AI API is running"
    }


if __name__ == "__main__":
    app.run(debug=True)