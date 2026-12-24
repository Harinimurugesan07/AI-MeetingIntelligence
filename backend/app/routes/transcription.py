
from flask import Blueprint, request, jsonify, current_app
import os
import uuid
import traceback
from datetime import datetime, timezone
from collections import defaultdict
from werkzeug.utils import secure_filename

from app.services.audio_service import (
    AudioProcessingError,
    preprocess_audio
)

from app.services.whisper_service import (
    WhisperModelError,
    transcribe_audio
)

from app.services.diarization_service import (
    DiarizationServiceError,
    diarize_audio,
    assign_speakers_to_transcript,
    format_speaker_transcript
)

from app.services.llm_service import (
    OllamaServiceError,
    analyze_transcript
)

from app.services.speaker_identification_service import (
    extract_speaker_names,
    assign_speaker_names
)
from app.database import db
from app.models.transcription import Meeting, ActionItem


transcription_bp = Blueprint("transcription", __name__)


# --------------------------------------------------
# Upload Configuration
# --------------------------------------------------

UPLOAD_FOLDER = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(__file__))),
    "uploads"
)

ALLOWED_EXTENSIONS = {"wav", "mp3", "m4a", "flac", "ogg", "mp4", "mov", "mkv", "webm"}
AUDIO_EXTENSIONS = {"wav", "mp3", "m4a", "flac", "ogg"}
VIDEO_EXTENSIONS = {"mp4", "mov", "mkv", "webm"}

MAX_AUDIO_SIZE = int(os.getenv("MAX_AUDIO_SIZE_MB", "25")) * 1024 * 1024
MAX_VIDEO_SIZE = int(os.getenv("MAX_VIDEO_SIZE_MB", "100")) * 1024 * 1024
MAX_REQUEST_SIZE = MAX_VIDEO_SIZE + 1024 * 1024

os.makedirs(UPLOAD_FOLDER, exist_ok=True)


def calculate_speaker_analytics(speaker_transcript):
    durations = defaultdict(float)

    for segment in speaker_transcript:
        speaker = segment.get("speaker")
        start = segment.get("start")
        end = segment.get("end")

        if (
            not isinstance(speaker, str)
            or speaker.upper() == "UNKNOWN"
            or isinstance(start, bool)
            or isinstance(end, bool)
            or not isinstance(start, (int, float))
            or not isinstance(end, (int, float))
            or end < start
        ):
            continue

        durations[speaker] += max(0.0, float(end) - float(start))

    total_duration = sum(durations.values())
    if total_duration <= 0:
        return []

    analytics = []
    for speaker, duration in sorted(durations.items(), key=lambda item: item[0]):
        analytics.append({
            "speaker": speaker,
            "duration_seconds": round(duration, 2),
            "participation_percentage": round((duration / total_duration) * 100, 1),
        })
    return analytics


def allowed_file(filename):
    return (
        "." in filename
        and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS
    )


# --------------------------------------------------
# Upload Size Configuration
# --------------------------------------------------

@transcription_bp.before_request
def configure_upload_limit():
    current_app.config["MAX_CONTENT_LENGTH"] = MAX_REQUEST_SIZE


@transcription_bp.app_errorhandler(413)
def handle_file_too_large(error):
    return jsonify({
        "success": False,
        "error": "The upload exceeds the allowed file size."
    }), 413


# --------------------------------------------------
# Audio Transcription API
# --------------------------------------------------

@transcription_bp.route("/transcribe", methods=["POST"])
def transcribe():

    # 1. Validate uploaded audio

    if "audio" not in request.files:
        return jsonify({
            "success": False,
            "error": "No audio file uploaded."
        }), 400

    audio = request.files["audio"]

    if not audio.filename:
        return jsonify({
            "success": False,
            "error": "No audio file selected."
        }), 400

    if not allowed_file(audio.filename):
        return jsonify({
            "success": False,
            "error": "Unsupported audio or video format.",
            "allowed_formats": sorted(ALLOWED_EXTENSIONS)
        }), 400

    # 2. Save uploaded audio safely

    original_filename = secure_filename(audio.filename)

    if not original_filename:
        return jsonify({
            "success": False,
            "error": "Invalid audio filename."
        }), 400

    unique_filename = f"{uuid.uuid4().hex}_{original_filename}"

    audio_path = os.path.join(
        UPLOAD_FOLDER,
        unique_filename
    )

    processed_audio_path = None

    try:
        # 3. Save and validate actual file size

        audio.save(audio_path)

        file_size = os.path.getsize(audio_path)

        if file_size == 0:
            return jsonify({
                "success": False,
                "error": "The uploaded audio file is empty."
            }), 400

        extension = original_filename.rsplit(".", 1)[1].lower()
        max_size = MAX_AUDIO_SIZE if extension in AUDIO_EXTENSIONS else MAX_VIDEO_SIZE

        if file_size > max_size:
            limit_mb = max_size // (1024 * 1024)
            media_type = "Audio" if extension in AUDIO_EXTENSIONS else "Video"
            return jsonify({
                "success": False,
                "error": f"{media_type} file must be {limit_mb} MB or smaller."
            }), 413

        # 4. Preprocess audio

        processed_audio_path = preprocess_audio(audio_path)

        # 5. Generate transcript using Whisper

        transcription = transcribe_audio(processed_audio_path)

        if not isinstance(transcription, dict):
            raise ValueError("Invalid transcription result")

        transcript_text = transcription.get("text", "")

        if not isinstance(transcript_text, str) or not transcript_text.strip():
            return jsonify({
                "success": False,
                "error": "No speech detected in the audio."
            }), 422

        # 6. Speaker diarization

        speaker_segments = diarize_audio(processed_audio_path)

        if not isinstance(speaker_segments, list) or not speaker_segments:
            raise ValueError("Invalid diarization result")

        # 7. Assign speakers to transcript segments

        whisper_segments = transcription.get("segments")

        if not isinstance(whisper_segments, list) or not whisper_segments:
            raise ValueError("Invalid Whisper segment result")

        speaker_transcript = assign_speakers_to_transcript(
            whisper_segments,
            speaker_segments
        )

        # 8. Identify explicit speaker names

        names = extract_speaker_names(transcript_text)

        # 9. Assign identified names

        speaker_transcript = assign_speaker_names(
            speaker_transcript,
            names
        )

        # 10. Format speaker transcript

        formatted_speaker_transcript = format_speaker_transcript(
            speaker_transcript
        )

        # 11. Generate meeting intelligence

        analysis = analyze_transcript(
            formatted_speaker_transcript
        )

        if not isinstance(analysis, dict):
            raise OllamaServiceError(
                "Invalid meeting intelligence response"
            )

        required_fields = (
            "cleaned_transcript",
            "summary",
            "keywords",
            "action_items",
            "decisions",
            "key_points"
        )

        if any(field not in analysis for field in required_fields):
            raise OllamaServiceError(
                "Meeting intelligence response is missing required fields"
            )

        if not isinstance(analysis["cleaned_transcript"], str):
            raise OllamaServiceError("Cleaned transcript is invalid")

        if not isinstance(analysis["summary"], str):
            raise OllamaServiceError("Meeting summary is invalid")

        for list_field in (
            "keywords",
            "action_items",
            "decisions",
            "key_points"
        ):
            if not isinstance(analysis[list_field], list):
                raise OllamaServiceError(
                    f"Meeting intelligence field '{list_field}' must be an array"
                )

        # 12. Prepare complete response

        intelligence = {
            "cleaned_transcript": analysis["cleaned_transcript"],
            "summary": analysis["summary"],
            "keywords": analysis["keywords"],
            "action_items": analysis["action_items"],
            "decisions": analysis["decisions"],
            "key_points": analysis["key_points"]
        }

        speaker_analytics = calculate_speaker_analytics(speaker_transcript)

        title = str(request.form.get("title", "")).strip() or original_filename.rsplit(".", 1)[0]
        meeting_date_value = str(request.form.get("meeting_date", "")).strip()
        meeting_date = datetime.now(timezone.utc)
        if meeting_date_value:
            try:
                meeting_date = datetime.fromisoformat(meeting_date_value.replace("Z", "+00:00"))
            except ValueError:
                meeting_date = datetime.now(timezone.utc)

        meeting = Meeting(
            title=title,
            meeting_date=meeting_date,
            filename=original_filename,
            transcript=transcript_text,
            formatted_speaker_transcript=formatted_speaker_transcript,
            cleaned_transcript=intelligence["cleaned_transcript"],
            summary=intelligence["summary"],
            keywords=intelligence["keywords"],
            decisions=intelligence["decisions"],
            key_points=intelligence["key_points"],
            speaker_analytics=speaker_analytics,
        )

        for item in intelligence["action_items"]:
            status = item.get("status", "Pending")
            if status not in {"Pending", "In Progress", "Completed"}:
                status = "Pending"
            meeting.action_items.append(ActionItem(
                task=str(item.get("task", "")).strip(),
                person=str(item.get("person") or "Team").strip(),
                deadline=str(item.get("deadline")).strip() if item.get("deadline") else None,
                status=status,
            ))

        db.session.add(meeting)
        db.session.commit()

        return jsonify({
            "success": True,
            "meeting_id": meeting.id,
            "filename": original_filename,
            "transcript": transcript_text,
            "speaker_transcript": speaker_transcript,
            "formatted_speaker_transcript": formatted_speaker_transcript,
            "speaker_analytics": speaker_analytics,
            "meeting_intelligence": intelligence,
            "analysis": intelligence
        }), 200

    # --------------------------------------------------
    # Error Handling
    # --------------------------------------------------

    except OllamaServiceError as e:
        current_app.logger.exception(
            "Meeting intelligence service error"
        )

        return jsonify({
            "success": False,
            "error": str(e)
        }), e.status_code

    except (
        AudioProcessingError,
        WhisperModelError,
        DiarizationServiceError
    ) as e:
        current_app.logger.exception(
            "Audio transcription service error"
        )

        return jsonify({
            "success": False,
            "error": str(e)
        }), 503

    except Exception:
        current_app.logger.exception(
            "Unexpected transcription error"
        )

        return jsonify({
            "success": False,
            "error": "Meeting transcription or analysis failed."
        }), 500

    # --------------------------------------------------
    # Temporary File Cleanup
    # --------------------------------------------------

    finally:
        for temporary_path in (
            processed_audio_path,
            audio_path
        ):
            if temporary_path and os.path.isfile(temporary_path):
                try:
                    os.remove(temporary_path)
                except OSError:
                    current_app.logger.warning(
                        "Unable to remove temporary audio file: %s",
                        temporary_path
                    )
