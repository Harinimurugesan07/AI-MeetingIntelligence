
from flask import Blueprint, request, jsonify, current_app
import os
import uuid
import traceback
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


transcription_bp = Blueprint("transcription", __name__)


# --------------------------------------------------
# Upload Configuration
# --------------------------------------------------

UPLOAD_FOLDER = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(__file__))),
    "uploads"
)

ALLOWED_EXTENSIONS = {"wav", "mp3", "m4a", "flac", "ogg"}

MAX_UPLOAD_SIZE = 25 * 1024 * 1024
MAX_REQUEST_SIZE = 26 * 1024 * 1024

os.makedirs(UPLOAD_FOLDER, exist_ok=True)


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
        "error": "Audio upload exceeds the maximum allowed size of 25 MB."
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
            "error": "Unsupported audio format.",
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

        if file_size > MAX_UPLOAD_SIZE:
            return jsonify({
                "success": False,
                "error": "Audio file must be 25 MB or smaller."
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

        return jsonify({
            "success": True,
            "filename": original_filename,
            "transcript": transcript_text,
            "speaker_transcript": speaker_transcript,
            "formatted_speaker_transcript": formatted_speaker_transcript,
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
