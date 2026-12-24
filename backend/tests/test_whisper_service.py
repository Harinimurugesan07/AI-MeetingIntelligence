
import pytest

from app.services import whisper_service


@pytest.fixture(autouse=True)
def reset_model(monkeypatch):
    monkeypatch.setattr(whisper_service, "model", None)


@pytest.fixture
def audio_file(tmp_path):
    path = tmp_path / "sample.wav"
    path.write_bytes(b"fake audio data")
    return str(path)


@pytest.fixture
def mock_whisper(monkeypatch):
    monkeypatch.setattr(
        whisper_service,
        "load_audio",
        lambda path: [0.1, 0.2, 0.3]
    )
    monkeypatch.setattr(whisper_service, "SAMPLE_RATE", 1)

    fake_model = type(
        "FakeModel",
        (),
        {
            "transcribe": lambda self, audio, **kwargs: {
                "text": "Hello everyone.",
                "segments": [
                    {
                        "start": 0.0,
                        "end": 2.0,
                        "text": "Hello everyone."
                    }
                ]
            }
        }
    )()

    monkeypatch.setattr(
        whisper_service,
        "get_model",
        lambda: fake_model
    )

    return fake_model


def test_transcribe_audio_success(audio_file, mock_whisper):
    result = whisper_service.transcribe_audio(audio_file)

    assert result["text"] == "Hello everyone."
    assert len(result["segments"]) == 1


def test_missing_audio_file():
    with pytest.raises(ValueError, match="existing audio file"):
        whisper_service.transcribe_audio("missing.wav")


def test_empty_audio_file(tmp_path):
    path = tmp_path / "empty.wav"
    path.write_bytes(b"")

    with pytest.raises(ValueError, match="empty"):
        whisper_service.transcribe_audio(str(path))


def test_model_loads_only_once(monkeypatch):
    calls = []

    def fake_load_model(name):
        calls.append(name)
        return object()

    monkeypatch.setattr(
        whisper_service.whisper,
        "load_model",
        fake_load_model
    )

    first = whisper_service.get_model()
    second = whisper_service.get_model()

    assert first is second
    assert len(calls) == 1


def test_model_loading_failure(monkeypatch):
    def fail_load_model(name):
        raise RuntimeError("Model unavailable")

    monkeypatch.setattr(
        whisper_service.whisper,
        "load_model",
        fail_load_model
    )

    with pytest.raises(whisper_service.WhisperModelError):
        whisper_service.get_model()


def test_audio_loading_failure(audio_file, monkeypatch):
    monkeypatch.setattr(
        whisper_service,
        "load_audio",
        lambda path: (_ for _ in ()).throw(RuntimeError("Audio error"))
    )

    with pytest.raises(whisper_service.WhisperModelError):
        whisper_service.transcribe_audio(audio_file)


def test_transcription_failure(audio_file, monkeypatch):
    monkeypatch.setattr(whisper_service, "load_audio", lambda path: [0.1])
    monkeypatch.setattr(whisper_service, "get_model", lambda: type(
        "FakeModel",
        (),
        {
            "transcribe": lambda self, *args, **kwargs:
                (_ for _ in ()).throw(RuntimeError("Transcription error"))
        }
    )())

    with pytest.raises(whisper_service.WhisperModelError):
        whisper_service.transcribe_audio(audio_file)


@pytest.mark.parametrize("result", [
    None,
    [],
    "invalid",
    {"segments": []},
    {"text": None, "segments": []},
    {"text": "   ", "segments": []},
    {"text": "Hello", "segments": None},
    {"text": "Hello", "segments": "invalid"},
])
def test_invalid_transcription_result(audio_file, monkeypatch, result):
    monkeypatch.setattr(whisper_service, "load_audio", lambda path: [0.1])
    monkeypatch.setattr(whisper_service, "get_model", lambda: type(
        "FakeModel",
        (),
        {"transcribe": lambda self, *args, **kwargs: result}
    )())

    with pytest.raises(whisper_service.WhisperModelError):
        whisper_service.transcribe_audio(audio_file)


@pytest.mark.parametrize("segment", [
    None,
    "invalid",
    {},
    {"start": 0, "end": 1},
    {"start": 0, "end": 1, "text": None},
    {"start": "invalid", "end": 1, "text": "Hello"},
    {"start": 0, "end": "invalid", "text": "Hello"},
    {"start": -1, "end": 1, "text": "Hello"},
    {"start": 2, "end": 1, "text": "Hello"},
])
def test_invalid_segments(audio_file, monkeypatch, segment):
    result = {
        "text": "Hello",
        "segments": [segment]
    }

    monkeypatch.setattr(whisper_service, "load_audio", lambda path: [0.1])
    monkeypatch.setattr(whisper_service, "get_model", lambda: type(
        "FakeModel",
        (),
        {"transcribe": lambda self, *args, **kwargs: result}
    )())

    with pytest.raises(whisper_service.WhisperModelError):
        whisper_service.transcribe_audio(audio_file)
