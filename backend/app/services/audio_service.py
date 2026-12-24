import os
import shutil
import subprocess


VIDEO_EXTENSIONS = {"mp4", "mov", "mkv", "webm"}


class AudioProcessingError(RuntimeError):
    pass


def preprocess_audio(input_path: str) -> str:
    """
    Convert uploaded audio into a standard WAV format
    suitable for Whisper and Pyannote.

    Output:
    - WAV
    - PCM 16-bit
    - 16 kHz
    - Mono
    """

    if not os.path.isfile(input_path):
        raise AudioProcessingError("The uploaded audio file does not exist")

    if os.path.getsize(input_path) == 0:
        raise AudioProcessingError("The uploaded audio file is empty")

    ffmpeg_path = shutil.which("ffmpeg")
    if not ffmpeg_path:
        raise AudioProcessingError(
            "FFmpeg is unavailable. Install FFmpeg and ensure it is on PATH"
        )

    base_name = os.path.splitext(os.path.basename(input_path))[0]

    output_dir = os.path.dirname(input_path)
    output_path = os.path.join(
        output_dir,
        f"{base_name}_processed.wav"
    )

    extension = os.path.splitext(input_path)[1].lower().lstrip(".")

    command = [
        ffmpeg_path,
        "-y",
        "-i", input_path,
    ]

    if extension in VIDEO_EXTENSIONS:
        command.extend(["-vn"])

    command.extend([
        "-ar", "16000",
        "-ac", "1",
        "-sample_fmt", "s16",
        output_path
    ])

    try:
        subprocess.run(
            command,
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE
        )
    except subprocess.CalledProcessError as exc:
        stderr = exc.stderr.decode("utf-8", errors="replace") if exc.stderr else ""
        raise AudioProcessingError(
            f"FFmpeg could not process the uploaded audio: {stderr.strip()}"
        ) from exc

    if not os.path.isfile(output_path) or os.path.getsize(output_path) == 0:
        raise AudioProcessingError(
            "FFmpeg did not produce a valid processed WAV file"
        )

    return output_path