
import math
import os
import threading

from dotenv import load_dotenv
from pyannote.audio import Pipeline


load_dotenv()

pipeline = None
pipeline_lock = threading.Lock()


class DiarizationServiceError(RuntimeError):
    pass


def get_pipeline():
    global pipeline

    if pipeline is not None:
        return pipeline

    hf_token = os.getenv("HF_TOKEN")
    if not hf_token:
        raise DiarizationServiceError(
            "HF_TOKEN is not set. Configure it in backend/.env before speaker diarization"
        )

    with pipeline_lock:
        if pipeline is None:
            try:
                pipeline = Pipeline.from_pretrained(
                    "pyannote/speaker-diarization-community-1",
                    token=hf_token
                )
            except Exception as exc:
                raise DiarizationServiceError(
                    f"Unable to initialize the Pyannote diarization pipeline: {exc}"
                ) from exc

    return pipeline


def diarize_audio(audio_path: str):
    if not os.path.isfile(audio_path):
        raise ValueError("Diarization requires an existing audio file")

    try:
        output = get_pipeline()(audio_path)
    except DiarizationServiceError:
        raise
    except Exception as exc:
        raise DiarizationServiceError(
            f"Speaker diarization failed: {exc}"
        ) from exc

    try:
        diarization = output.exclusive_speaker_diarization
    except AttributeError as exc:
        raise DiarizationServiceError(
            "Pyannote returned no exclusive speaker diarization result"
        ) from exc

    segments = []

    try:
        tracks = list(diarization.itertracks(yield_label=True))
    except Exception as exc:
        raise DiarizationServiceError(
            f"Pyannote returned an invalid diarization result: {exc}"
        ) from exc

    for track in tracks:
        if not isinstance(track, (tuple, list)) or len(track) != 3:
            raise DiarizationServiceError(
                "Pyannote returned an invalid speaker segment"
            )

        turn, _, speaker = track

        if not hasattr(turn, "start") or not hasattr(turn, "end"):
            raise DiarizationServiceError(
                "Pyannote speaker segment has invalid timestamps"
            )

        if not isinstance(speaker, str) or not speaker.strip():
            raise DiarizationServiceError(
                "Pyannote returned an invalid speaker label"
            )

        try:
            start = float(turn.start)
            end = float(turn.end)
        except (TypeError, ValueError, OverflowError) as exc:
            raise DiarizationServiceError(
                "Pyannote returned invalid speaker timestamps"
            ) from exc

        if (
            not math.isfinite(start)
            or not math.isfinite(end)
            or start < 0
        ):
            raise DiarizationServiceError(
                "Pyannote returned invalid speaker timestamps"
            )

        if end < start:
            raise DiarizationServiceError(
                "Pyannote returned an ending timestamp before its start"
            )

        segments.append({
            "speaker": speaker.replace("SPEAKER_", "Speaker "),
            "start": round(start, 2),
            "end": round(end, 2)
        })

    if not segments:
        raise DiarizationServiceError(
            "Pyannote returned no speaker segments"
        )

    return segments


def assign_speakers_to_transcript(transcript_segments, speaker_segments):
    if not isinstance(transcript_segments, list):
        raise DiarizationServiceError(
            "Invalid Whisper speaker segment input"
        )

    if not isinstance(speaker_segments, list):
        raise DiarizationServiceError(
            "Invalid Pyannote speaker segment input"
        )

    def validate_timestamps(segment, source):
        start = segment.get("start")
        end = segment.get("end")

        if (
            isinstance(start, bool)
            or isinstance(end, bool)
            or not isinstance(start, (int, float))
            or not isinstance(end, (int, float))
            or not math.isfinite(start)
            or not math.isfinite(end)
            or start < 0
            or end < start
        ):
            raise DiarizationServiceError(
                f"Invalid timestamps in {source} segment"
            )

        return float(start), float(end)

    for segment in transcript_segments:
        if not isinstance(segment, dict):
            raise DiarizationServiceError(
                "Invalid Whisper transcript segment"
            )

        if not all(key in segment for key in ("start", "end", "text")):
            raise DiarizationServiceError(
                "Whisper transcript segment is missing start, end, or text"
            )

        if not isinstance(segment["text"], str):
            raise DiarizationServiceError(
                "Invalid text in Whisper transcript segment"
            )

        validate_timestamps(segment, "Whisper")

    for segment in speaker_segments:
        if not isinstance(segment, dict):
            raise DiarizationServiceError(
                "Invalid Pyannote speaker segment"
            )

        if not all(key in segment for key in ("speaker", "start", "end")):
            raise DiarizationServiceError(
                "Pyannote speaker segment is missing required fields"
            )

        if (
            not isinstance(segment["speaker"], str)
            or not segment["speaker"].strip()
        ):
            raise DiarizationServiceError(
                "Invalid speaker label in Pyannote segment"
            )

        validate_timestamps(segment, "Pyannote")

    results = []
    speaker_map = {}

    for segment in transcript_segments:
        start = float(segment["start"])
        end = float(segment["end"])

        speaker_times = {}

        for speaker_segment in speaker_segments:
            overlap_start = max(
                start,
                float(speaker_segment["start"])
            )
            overlap_end = min(
                end,
                float(speaker_segment["end"])
            )

            overlap = max(0, overlap_end - overlap_start)

            speaker = speaker_segment["speaker"]

            if overlap > 0:
                speaker_times[speaker] = (
                    speaker_times.get(speaker, 0) + overlap
                )

        if speaker_times:
            raw_speaker = max(
                speaker_times,
                key=speaker_times.get
            )

            if raw_speaker not in speaker_map:
                speaker_map[raw_speaker] = (
                    f"Speaker {len(speaker_map) + 1}"
                )

            speaker = speaker_map[raw_speaker]
        else:
            speaker = "UNKNOWN"

        results.append({
            "speaker": speaker,
            "start": round(start, 2),
            "end": round(end, 2),
            "text": segment["text"].strip()
        })

    return results


def format_speaker_transcript(speaker_transcript):
    """
    Convert speaker transcript segments into a readable format.
    """

    lines = []

    for segment in speaker_transcript:
        start = segment["start"]
        end = segment["end"]
        speaker = segment["speaker"]
        text = segment["text"]

        start_time = format_timestamp(start)
        end_time = format_timestamp(end)

        lines.append(
            f"[{start_time} - {end_time}] {speaker}:\n{text}"
        )

    return "\n\n".join(lines)


def format_timestamp(seconds):
    """
    Convert seconds into MM:SS format.
    """

    minutes = int(seconds // 60)
    seconds = int(seconds % 60)

    return f"{minutes:02d}:{seconds:02d}"
