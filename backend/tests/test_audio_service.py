import subprocess

import pytest

from app.services import audio_service
from app.services.audio_service import (
    AudioProcessingError,
    preprocess_audio,
)


def test_missing_input_file_raises_error(tmp_path):
    missing_file = tmp_path / "missing.wav"

    with pytest.raises(AudioProcessingError, match="does not exist"):
        preprocess_audio(str(missing_file))


def test_empty_input_file_raises_error(tmp_path):
    input_file = tmp_path / "empty.wav"
    input_file.write_bytes(b"")

    with pytest.raises(AudioProcessingError, match="empty"):
        preprocess_audio(str(input_file))


def test_ffmpeg_not_installed_raises_error(tmp_path, monkeypatch):
    input_file = tmp_path / "meeting.mp3"
    input_file.write_bytes(b"audio data")

    monkeypatch.setattr(audio_service.shutil, "which", lambda _: None)

    with pytest.raises(AudioProcessingError, match="FFmpeg is unavailable"):
        preprocess_audio(str(input_file))


def test_ffmpeg_processing_failure_is_wrapped(tmp_path, monkeypatch):
    input_file = tmp_path / "meeting.mp3"
    input_file.write_bytes(b"audio data")

    monkeypatch.setattr(
        audio_service.shutil,
        "which",
        lambda _: "ffmpeg",
    )

    def mock_run(*args, **kwargs):
        raise subprocess.CalledProcessError(
            returncode=1,
            cmd=args[0],
            stderr=b"Invalid audio format",
        )

    monkeypatch.setattr(audio_service.subprocess, "run", mock_run)

    with pytest.raises(AudioProcessingError, match="Invalid audio format"):
        preprocess_audio(str(input_file))


def test_missing_output_file_raises_error(tmp_path, monkeypatch):
    input_file = tmp_path / "meeting.mp3"
    input_file.write_bytes(b"audio data")

    monkeypatch.setattr(
        audio_service.shutil,
        "which",
        lambda _: "ffmpeg",
    )
    monkeypatch.setattr(
        audio_service.subprocess,
        "run",
        lambda *args, **kwargs: None,
    )

    with pytest.raises(AudioProcessingError, match="valid processed WAV"):
        preprocess_audio(str(input_file))


def test_empty_output_file_raises_error(tmp_path, monkeypatch):
    input_file = tmp_path / "meeting.mp3"
    input_file.write_bytes(b"audio data")

    output_file = tmp_path / "meeting_processed.wav"

    monkeypatch.setattr(
        audio_service.shutil,
        "which",
        lambda _: "ffmpeg",
    )

    def mock_run(*args, **kwargs):
        output_file.write_bytes(b"")

    monkeypatch.setattr(audio_service.subprocess, "run", mock_run)

    with pytest.raises(AudioProcessingError, match="valid processed WAV"):
        preprocess_audio(str(input_file))


def test_video_extracts_audio_without_video_stream(tmp_path, monkeypatch):
    input_file = tmp_path / "meeting.mp4"
    input_file.write_bytes(b"video data")

    output_file = tmp_path / "meeting_processed.wav"
    captured = {}

    monkeypatch.setattr(audio_service.shutil, "which", lambda _: "ffmpeg")

    def mock_run(command, **kwargs):
        captured["command"] = command
        output_file.write_bytes(b"processed wav data")

    monkeypatch.setattr(audio_service.subprocess, "run", mock_run)

    result = preprocess_audio(str(input_file))

    assert result == str(output_file)
    assert "-vn" in captured["command"]
    assert captured["command"].index("-vn") < captured["command"].index("-ar")


def test_successful_audio_preprocessing(tmp_path, monkeypatch):
    input_file = tmp_path / "meeting.mp3"
    input_file.write_bytes(b"audio data")

    output_file = tmp_path / "meeting_processed.wav"
    captured = {}

    monkeypatch.setattr(
        audio_service.shutil,
        "which",
        lambda _: "ffmpeg",
    )

    def mock_run(command, **kwargs):
        captured["command"] = command
        captured["kwargs"] = kwargs
        output_file.write_bytes(b"processed wav data")

    monkeypatch.setattr(audio_service.subprocess, "run", mock_run)

    result = preprocess_audio(str(input_file))

    assert result == str(output_file)
    assert output_file.exists()

    command = captured["command"]

    assert command[0] == "ffmpeg"
    assert "-ar" in command
    assert command[command.index("-ar") + 1] == "16000"
    assert "-ac" in command
    assert command[command.index("-ac") + 1] == "1"
    assert "-sample_fmt" in command
    assert command[command.index("-sample_fmt") + 1] == "s16"

    assert captured["kwargs"]["check"] is True
    assert captured["kwargs"]["stdout"] == subprocess.PIPE
    assert captured["kwargs"]["stderr"] == subprocess.PIPE
