
from io import BytesIO

import pytest

from main import app
from app.routes import transcription as transcription_route


@pytest.fixture
def client():
    app.config["TESTING"] = True

    with app.test_client() as test_client:
        yield test_client


@pytest.fixture
def mock_pipeline(monkeypatch, tmp_path):
    """Mock AI services so tests do not load actual AI models."""

    monkeypatch.setattr(
        transcription_route,
        "UPLOAD_FOLDER",
        str(tmp_path)
    )

    monkeypatch.setattr(
        transcription_route,
        "preprocess_audio",
        lambda path: path
    )

    monkeypatch.setattr(
        transcription_route,
        "transcribe_audio",
        lambda path: {
            "text": "We will launch the project next week.",
            "segments": [
                {
                    "start": 0,
                    "end": 3,
                    "text": "We will launch the project next week."
                }
            ]
        }
    )

    monkeypatch.setattr(
        transcription_route,
        "diarize_audio",
        lambda path: [
            {
                "start": 0,
                "end": 3,
                "speaker": "SPEAKER_00"
            }
        ]
    )

    monkeypatch.setattr(
        transcription_route,
        "assign_speakers_to_transcript",
        lambda whisper_segments, speaker_segments: [
            {
                "speaker": "SPEAKER_00",
                "text": "We will launch the project next week."
            }
        ]
    )

    monkeypatch.setattr(
        transcription_route,
        "extract_speaker_names",
        lambda text: {}
    )

    monkeypatch.setattr(
        transcription_route,
        "assign_speaker_names",
        lambda transcript, names: transcript
    )

    monkeypatch.setattr(
        transcription_route,
        "format_speaker_transcript",
        lambda transcript: (
            "SPEAKER_00: We will launch the project next week."
        )
    )

    monkeypatch.setattr(
        transcription_route,
        "analyze_transcript",
        lambda transcript: {
            "cleaned_transcript": "We will launch the project next week.",
            "summary": "The project launch is planned for next week.",
            "keywords": ["project", "launch"],
            "action_items": [],
            "decisions": [],
            "key_points": ["Project launch next week."]
        }
    )


def test_missing_audio_file(client):
    response = client.post("/transcribe")

    assert response.status_code == 400
    assert response.json["success"] is False
    assert response.json["error"] == "No audio file uploaded."


def test_empty_filename(client):
    response = client.post(
        "/transcribe",
        data={
            "audio": (BytesIO(b"audio data"), "")
        },
        content_type="multipart/form-data"
    )

    assert response.status_code == 400
    assert response.json["error"] == "No audio file selected."


def test_unsupported_audio_format(client):
    response = client.post(
        "/transcribe",
        data={
            "audio": (BytesIO(b"audio data"), "meeting.txt")
        },
        content_type="multipart/form-data"
    )

    assert response.status_code == 400
    assert response.json["error"] == "Unsupported audio or video format."


def test_empty_audio_file(client, tmp_path, monkeypatch):
    monkeypatch.setattr(
        transcription_route,
        "UPLOAD_FOLDER",
        str(tmp_path)
    )

    response = client.post(
        "/transcribe",
        data={
            "audio": (BytesIO(b""), "empty.wav")
        },
        content_type="multipart/form-data"
    )

    assert response.status_code == 400
    assert response.json["error"] == "The uploaded audio file is empty."


def test_audio_exceeds_upload_limit(
    client,
    tmp_path,
    monkeypatch
):
    monkeypatch.setattr(
        transcription_route,
        "UPLOAD_FOLDER",
        str(tmp_path)
    )

    # Reduce the limit for testing instead of uploading 25 MB.
    monkeypatch.setattr(
        transcription_route,
        "MAX_AUDIO_SIZE",
        1024 * 1024
    )

    response = client.post(
        "/transcribe",
        data={
            "audio": (BytesIO(b"1" * (1024 * 1024 + 1)), "large.wav")
        },
        content_type="multipart/form-data"
    )

    assert response.status_code == 413
    assert response.json["success"] is False
    assert response.json["error"] == (
        "Audio file must be 1 MB or smaller."
    )


def test_successful_video_transcription(client, mock_pipeline, tmp_path):
    response = client.post(
        "/transcribe",
        data={
            "title": "Product Review",
            "audio": (BytesIO(b"valid video data"), "product-review.mp4"),
        },
        content_type="multipart/form-data",
    )

    assert response.status_code == 200
    assert response.json["filename"] == "product-review.mp4"
    assert response.json["success"] is True
    assert list(tmp_path.iterdir()) == []


def test_no_speech_detected(client, mock_pipeline, monkeypatch):
    monkeypatch.setattr(
        transcription_route,
        "transcribe_audio",
        lambda path: {
            "text": "   ",
            "segments": []
        }
    )

    response = client.post(
        "/transcribe",
        data={
            "audio": (BytesIO(b"valid audio data"), "meeting.wav")
        },
        content_type="multipart/form-data"
    )

    assert response.status_code == 422
    assert response.json["success"] is False
    assert response.json["error"] == "No speech detected in the audio."


def test_successful_transcription(client, mock_pipeline, tmp_path):
    response = client.post(
        "/transcribe",
        data={
            "audio": (BytesIO(b"valid audio data"), "meeting.wav")
        },
        content_type="multipart/form-data"
    )

    assert response.status_code == 200

    data = response.json

    assert data["success"] is True
    assert data["filename"] == "meeting.wav"
    assert "project next week" in data["transcript"]
    assert data["meeting_intelligence"]["summary"] == (
        "The project launch is planned for next week."
    )

    # Both response fields should contain the same intelligence.
    assert data["analysis"] == data["meeting_intelligence"]

    # Temporary audio should be deleted after processing.
    assert list(tmp_path.iterdir()) == []



def test_preprocessing_failure_cleanup(client, mock_pipeline, tmp_path, monkeypatch):
    def fail(path):
        raise transcription_route.AudioProcessingError("FFmpeg failed")

    monkeypatch.setattr(transcription_route, "preprocess_audio", fail)

    response = client.post(
        "/transcribe",
        data={"audio": (BytesIO(b"valid audio data"), "meeting.wav")},
        content_type="multipart/form-data"
    )

    assert response.status_code == 503
    assert response.json["success"] is False
    assert list(tmp_path.iterdir()) == []


def test_whisper_failure_cleanup(client, mock_pipeline, tmp_path, monkeypatch):
    def fail(path):
        raise transcription_route.WhisperModelError("Whisper failed")

    monkeypatch.setattr(transcription_route, "transcribe_audio", fail)

    response = client.post(
        "/transcribe",
        data={"audio": (BytesIO(b"valid audio data"), "meeting.wav")},
        content_type="multipart/form-data"
    )

    assert response.status_code == 503
    assert response.json["success"] is False
    assert list(tmp_path.iterdir()) == []


def test_diarization_failure_cleanup(client, mock_pipeline, tmp_path, monkeypatch):
    def fail(path):
        raise transcription_route.DiarizationServiceError("Diarization failed")

    monkeypatch.setattr(transcription_route, "diarize_audio", fail)

    response = client.post(
        "/transcribe",
        data={"audio": (BytesIO(b"valid audio data"), "meeting.wav")},
        content_type="multipart/form-data"
    )

    assert response.status_code == 503
    assert response.json["success"] is False
    assert list(tmp_path.iterdir()) == []


def test_ollama_failure_cleanup(client, mock_pipeline, tmp_path, monkeypatch):
    def fail(transcript):
        raise transcription_route.OllamaServiceError("Ollama failed")

    monkeypatch.setattr(transcription_route, "analyze_transcript", fail)

    response = client.post(
        "/transcribe",
        data={"audio": (BytesIO(b"valid audio data"), "meeting.wav")},
        content_type="multipart/form-data"
    )

    assert response.status_code == 502
    assert response.json["success"] is False
    assert list(tmp_path.iterdir()) == []


def test_unexpected_error_cleanup(client, mock_pipeline, tmp_path, monkeypatch):
    def fail(whisper_segments, speaker_segments):
        raise ValueError("Unexpected processing error")

    monkeypatch.setattr(
        transcription_route,
        "assign_speakers_to_transcript",
        fail
    )

    response = client.post(
        "/transcribe",
        data={"audio": (BytesIO(b"valid audio data"), "meeting.wav")},
        content_type="multipart/form-data"
    )

    assert response.status_code == 500
    assert response.json["success"] is False
    assert response.json["error"] == (
        "Meeting transcription or analysis failed."
    )
    assert list(tmp_path.iterdir()) == []

def test_preprocessing_failure_cleanup(client, mock_pipeline, tmp_path, monkeypatch):
    def fail(path):
        raise transcription_route.AudioProcessingError("FFmpeg failed")

    monkeypatch.setattr(transcription_route, "preprocess_audio", fail)

    response = client.post(
        "/transcribe",
        data={"audio": (BytesIO(b"valid audio data"), "meeting.wav")},
        content_type="multipart/form-data"
    )

    assert response.status_code == 503
    assert response.json["success"] is False
    assert list(tmp_path.iterdir()) == []


def test_whisper_failure_cleanup(client, mock_pipeline, tmp_path, monkeypatch):
    def fail(path):
        raise transcription_route.WhisperModelError("Whisper failed")

    monkeypatch.setattr(transcription_route, "transcribe_audio", fail)

    response = client.post(
        "/transcribe",
        data={"audio": (BytesIO(b"valid audio data"), "meeting.wav")},
        content_type="multipart/form-data"
    )

    assert response.status_code == 503
    assert response.json["success"] is False
    assert list(tmp_path.iterdir()) == []


def test_diarization_failure_cleanup(client, mock_pipeline, tmp_path, monkeypatch):
    def fail(path):
        raise transcription_route.DiarizationServiceError("Diarization failed")

    monkeypatch.setattr(transcription_route, "diarize_audio", fail)

    response = client.post(
        "/transcribe",
        data={"audio": (BytesIO(b"valid audio data"), "meeting.wav")},
        content_type="multipart/form-data"
    )

    assert response.status_code == 503
    assert response.json["success"] is False
    assert list(tmp_path.iterdir()) == []


def test_ollama_failure_cleanup(client, mock_pipeline, tmp_path, monkeypatch):
    def fail(transcript):
        raise transcription_route.OllamaServiceError("Ollama failed")

    monkeypatch.setattr(transcription_route, "analyze_transcript", fail)

    response = client.post(
        "/transcribe",
        data={"audio": (BytesIO(b"valid audio data"), "meeting.wav")},
        content_type="multipart/form-data"
    )

    assert response.status_code == 502
    assert response.json["success"] is False
    assert list(tmp_path.iterdir()) == []


def test_unexpected_error_cleanup(client, mock_pipeline, tmp_path, monkeypatch):
    def fail(whisper_segments, speaker_segments):
        raise ValueError("Unexpected processing error")

    monkeypatch.setattr(
        transcription_route,
        "assign_speakers_to_transcript",
        fail
    )

    response = client.post(
        "/transcribe",
        data={"audio": (BytesIO(b"valid audio data"), "meeting.wav")},
        content_type="multipart/form-data"
    )

    assert response.status_code == 500
    assert response.json["success"] is False
    assert response.json["error"] == (
        "Meeting transcription or analysis failed."
    )
    assert list(tmp_path.iterdir()) == []
