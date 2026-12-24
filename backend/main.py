from flask import Flask
from flask_cors import CORS

from app.routes.health import health_bp
from app.routes.transcription import transcription_bp


app = Flask(__name__)

CORS(app)

app.register_blueprint(transcription_bp)
app.register_blueprint(health_bp)


@app.route("/")
def home():
    return {
        "message": "Speech Transcription AI API is running"
    }


if __name__ == "__main__":
    app.run(debug=True)