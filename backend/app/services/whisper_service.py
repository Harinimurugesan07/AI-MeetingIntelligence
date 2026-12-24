
import math
import os
import threading

import whisper
from whisper.audio import SAMPLE_RATE, load_audio


MODEL_NAME = os.getenv("WHISPER_MODEL", "small")
model = None
model_lock = threading.Lock()


class WhisperModelError(RuntimeError):
    pass


def get_model():
    global model

    if model is not None:
        return model

    with model_lock:
        if model is None:
            try:
                model = whisper.load_model(MODEL_NAME)
            except Exception as exc:
                raise WhisperModelError(
                    f"Unable to load the Whisper {MODEL_NAME} model: {exc}"
                ) from exc

    return model


def transcribe_audio(audio_path: str):
    if not os.path.isfile(audio_path):
        raise ValueError("Whisper transcription requires an existing audio file")

    if os.path.getsize(audio_path) == 0:
        raise ValueError("The processed audio file is empty")

    try:
        audio = load_audio(audio_path)
        duration = len(audio) / SAMPLE_RATE

        result = get_model().transcribe(
            audio,
            task="transcribe",
            fp16=False,
            temperature=0,
            beam_size=5,
            condition_on_previous_text=duration > 30
        )

    except WhisperModelError:
        raise

    except Exception as exc:
        raise WhisperModelError(
            f"Whisper transcription failed: {exc}"
        ) from exc

    if not isinstance(result, dict):
        raise WhisperModelError("Whisper returned an invalid transcription result")

    text = result.get("text")
    segments = result.get("segments")

    if not isinstance(text, str) or not text.strip():
        raise WhisperModelError("Whisper returned invalid transcript text")

    if not isinstance(segments, list):
        raise WhisperModelError("Whisper returned invalid transcription segments")

    for segment in segments:

        if not isinstance(segment, dict):
            raise WhisperModelError(
                "Whisper returned an invalid transcription segment"
            )

        if not all(key in segment for key in ("start", "end", "text")):
            raise WhisperModelError(
                "Whisper transcription segment is missing start, end, or text"
            )

        start = segment["start"]
        end = segment["end"]
        segment_text = segment["text"]

        if (
            isinstance(start, bool)
            or not isinstance(start, (int, float))
            or not math.isfinite(start)
            or start < 0
        ):
            raise WhisperModelError(
                "Whisper returned an invalid segment start timestamp"
            )

        if (
            isinstance(end, bool)
            or not isinstance(end, (int, float))
            or not math.isfinite(end)
            or end < 0
            or end < start
        ):
            raise WhisperModelError(
                "Whisper returned an invalid segment end timestamp"
            )

        if not isinstance(segment_text, str):
            raise WhisperModelError(
                "Whisper returned invalid segment text"
            )

    return result
