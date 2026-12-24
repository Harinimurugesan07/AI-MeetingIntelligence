
import pytest

from app.services import diarization_service


def test_get_pipeline_requires_hf_token(monkeypatch):
    monkeypatch.setattr(diarization_service, "pipeline", None)
    monkeypatch.delenv("HF_TOKEN", raising=False)

    with pytest.raises(
        diarization_service.DiarizationServiceError,
        match="HF_TOKEN is not set"
    ):
        diarization_service.get_pipeline()


def test_get_pipeline_loads_model_once(monkeypatch):
    monkeypatch.setattr(diarization_service, "pipeline", None)
    monkeypatch.setenv("HF_TOKEN", "test-token")

    calls = []

    class FakePipeline:
        @staticmethod
        def from_pretrained(model_name, token):
            calls.append((model_name, token))
            return fake_model

    fake_model = object()

    monkeypatch.setattr(
        diarization_service,
        "Pipeline",
        FakePipeline
    )

    first = diarization_service.get_pipeline()
    second = diarization_service.get_pipeline()

    assert first is fake_model
    assert second is fake_model
    assert len(calls) == 1
    assert calls[0] == (
        "pyannote/speaker-diarization-community-1",
        "test-token"
    )


def test_get_pipeline_wraps_model_loading_error(monkeypatch):
    monkeypatch.setattr(diarization_service, "pipeline", None)
    monkeypatch.setenv("HF_TOKEN", "test-token")

    class FakePipeline:
        @staticmethod
        def from_pretrained(model_name, token):
            raise RuntimeError("Model loading failed")

    monkeypatch.setattr(
        diarization_service,
        "Pipeline",
        FakePipeline
    )

    with pytest.raises(
        diarization_service.DiarizationServiceError,
        match="Unable to initialize"
    ):
        diarization_service.get_pipeline()



from types import SimpleNamespace


def test_diarize_audio_rejects_missing_file():
    with pytest.raises(ValueError, match="existing audio file"):
        diarization_service.diarize_audio("missing_audio.wav")


def test_diarize_audio_wraps_pipeline_error(tmp_path, monkeypatch):
    audio_file = tmp_path / "audio.wav"
    audio_file.write_bytes(b"audio")

    def fake_get_pipeline():
        raise RuntimeError("Pipeline failed")

    monkeypatch.setattr(
        diarization_service,
        "get_pipeline",
        fake_get_pipeline
    )

    with pytest.raises(
        diarization_service.DiarizationServiceError,
        match="Speaker diarization failed"
    ):
        diarization_service.diarize_audio(str(audio_file))


def test_diarize_audio_rejects_missing_diarization(tmp_path, monkeypatch):
    audio_file = tmp_path / "audio.wav"
    audio_file.write_bytes(b"audio")

    class FakePipeline:
        def __call__(self, audio_path):
            return SimpleNamespace()

    monkeypatch.setattr(
        diarization_service,
        "get_pipeline",
        lambda: FakePipeline()
    )

    with pytest.raises(
        diarization_service.DiarizationServiceError,
        match="no exclusive speaker diarization"
    ):
        diarization_service.diarize_audio(str(audio_file))


def test_diarize_audio_rejects_empty_segments(tmp_path, monkeypatch):
    audio_file = tmp_path / "audio.wav"
    audio_file.write_bytes(b"audio")

    class FakeDiarization:
        def itertracks(self, yield_label=True):
            return iter([])

    class FakePipeline:
        def __call__(self, audio_path):
            return SimpleNamespace(
                exclusive_speaker_diarization=FakeDiarization()
            )

    monkeypatch.setattr(
        diarization_service,
        "get_pipeline",
        lambda: FakePipeline()
    )

    with pytest.raises(
        diarization_service.DiarizationServiceError,
        match="no speaker segments"
    ):
        diarization_service.diarize_audio(str(audio_file))



def test_diarize_audio_returns_valid_speaker_segments(tmp_path, monkeypatch):
    audio_file = tmp_path / "audio.wav"
    audio_file.write_bytes(b"audio")

    class FakeDiarization:
        def itertracks(self, yield_label=True):
            return iter([
                (SimpleNamespace(start=0.25, end=2.75), None, "SPEAKER_00"),
                (SimpleNamespace(start=3.0, end=5.5), None, "SPEAKER_01")
            ])

    class FakePipeline:
        def __call__(self, audio_path):
            return SimpleNamespace(
                exclusive_speaker_diarization=FakeDiarization()
            )

    monkeypatch.setattr(
        diarization_service,
        "get_pipeline",
        lambda: FakePipeline()
    )

    result = diarization_service.diarize_audio(str(audio_file))

    assert result == [
        {"speaker": "Speaker 00", "start": 0.25, "end": 2.75},
        {"speaker": "Speaker 01", "start": 3.0, "end": 5.5}
    ]


@pytest.mark.parametrize(
    "track",
    [
        ("invalid", None, "SPEAKER_00"),
        (SimpleNamespace(start=1, end=2), None, ""),
        (SimpleNamespace(start=float("nan"), end=2), None, "SPEAKER_00"),
        (SimpleNamespace(start=3, end=2), None, "SPEAKER_00")
    ]
)
def test_diarize_audio_rejects_invalid_segments(
    tmp_path, monkeypatch, track
):
    audio_file = tmp_path / "audio.wav"
    audio_file.write_bytes(b"audio")

    class FakeDiarization:
        def itertracks(self, yield_label=True):
            return iter([track])

    class FakePipeline:
        def __call__(self, audio_path):
            return SimpleNamespace(
                exclusive_speaker_diarization=FakeDiarization()
            )

    monkeypatch.setattr(
        diarization_service,
        "get_pipeline",
        lambda: FakePipeline()
    )

    with pytest.raises(diarization_service.DiarizationServiceError):
        diarization_service.diarize_audio(str(audio_file))


def test_assign_speakers_to_transcript_matches_speakers():
    transcript = [
        {"start": 0.5, "end": 2.0, "text": "Hello everyone"},
        {"start": 3.0, "end": 4.5, "text": "Welcome back"}
    ]

    speakers = [
        {"speaker": "SPEAKER_A", "start": 0.0, "end": 2.5},
        {"speaker": "SPEAKER_B", "start": 2.5, "end": 5.0}
    ]

    result = diarization_service.assign_speakers_to_transcript(
        transcript, speakers
    )

    assert result == [
        {"speaker": "Speaker 1", "start": 0.5, "end": 2.0,
         "text": "Hello everyone"},
        {"speaker": "Speaker 2", "start": 3.0, "end": 4.5,
         "text": "Welcome back"}
    ]


def test_assign_speakers_uses_maximum_overlap():
    transcript = [
        {"start": 1.0, "end": 4.0, "text": "Discussion"}
    ]

    speakers = [
        {"speaker": "SPEAKER_A", "start": 1.0, "end": 2.0},
        {"speaker": "SPEAKER_B", "start": 2.0, "end": 4.0}
    ]

    result = diarization_service.assign_speakers_to_transcript(
        transcript, speakers
    )

    assert result[0]["speaker"] == "Speaker 1"
    assert result[0]["text"] == "Discussion"


def test_assign_speakers_marks_unmatched_segments_unknown():
    transcript = [
        {"start": 10.0, "end": 12.0, "text": "Unmatched speech"}
    ]

    speakers = [
        {"speaker": "SPEAKER_A", "start": 0.0, "end": 5.0}
    ]

    result = diarization_service.assign_speakers_to_transcript(
        transcript, speakers
    )

    assert result[0]["speaker"] == "UNKNOWN"


def test_assign_speakers_preserves_speaker_identity():
    transcript = [
        {"start": 0.0, "end": 1.0, "text": "First"},
        {"start": 2.0, "end": 3.0, "text": "Second"},
        {"start": 4.0, "end": 5.0, "text": "Third"}
    ]

    speakers = [
        {"speaker": "SPEAKER_A", "start": 0.0, "end": 1.5},
        {"speaker": "SPEAKER_B", "start": 2.0, "end": 3.5},
        {"speaker": "SPEAKER_A", "start": 4.0, "end": 5.5}
    ]

    result = diarization_service.assign_speakers_to_transcript(
        transcript, speakers
    )

    assert [item["speaker"] for item in result] == [
        "Speaker 1", "Speaker 2", "Speaker 1"
    ]



@pytest.mark.parametrize("transcript", [
    None,
    "invalid",
    {},
    [None],
    [{"start": 0, "end": 1}],
    [{"start": 0, "end": 1, "text": None}],
])
def test_assign_speakers_rejects_invalid_transcript(transcript):
    with pytest.raises(diarization_service.DiarizationServiceError):
        diarization_service.assign_speakers_to_transcript(
            transcript, []
        )


@pytest.mark.parametrize("speakers", [
    None,
    "invalid",
    {},
])
def test_assign_speakers_rejects_invalid_speaker_list(speakers):
    with pytest.raises(diarization_service.DiarizationServiceError):
        diarization_service.assign_speakers_to_transcript(
            [], speakers
        )


def test_assign_speakers_rejects_malformed_speaker_segment():
    transcript = [
        {"start": 0, "end": 1, "text": "Hello"}
    ]

    speakers = [
        {"speaker": "SPEAKER_A", "start": 0}
    ]

    with pytest.raises(diarization_service.DiarizationServiceError):
        diarization_service.assign_speakers_to_transcript(
            transcript, speakers
        )


@pytest.mark.parametrize("start, end", [
    (float("nan"), 1),
    (0, float("inf")),
    (-1, 2),
    (3, 2),
    ("zero", 2),
    (True, 2),
])
def test_assign_speakers_rejects_invalid_transcript_timestamps(
    start, end
):
    transcript = [
        {"start": start, "end": end, "text": "Hello"}
    ]

    with pytest.raises(diarization_service.DiarizationServiceError):
        diarization_service.assign_speakers_to_transcript(
            transcript, []
        )


@pytest.mark.parametrize("speaker", [
    "",
    "   ",
    None,
    123,
])
def test_assign_speakers_rejects_invalid_speaker_labels(speaker):
    transcript = [
        {"start": 0, "end": 1, "text": "Hello"}
    ]

    speakers = [
        {"speaker": speaker, "start": 0, "end": 1}
    ]

    with pytest.raises(diarization_service.DiarizationServiceError):
        diarization_service.assign_speakers_to_transcript(
            transcript, speakers
        )


@pytest.mark.parametrize("start, end", [
    (float("nan"), 1),
    (0, float("inf")),
    (-1, 2),
    (3, 2),
])
def test_assign_speakers_rejects_invalid_speaker_timestamps(
    start, end
):
    transcript = [
        {"start": 0, "end": 1, "text": "Hello"}
    ]

    speakers = [
        {"speaker": "SPEAKER_A", "start": start, "end": end}
    ]

    with pytest.raises(diarization_service.DiarizationServiceError):
        diarization_service.assign_speakers_to_transcript(
            transcript, speakers
        )

@pytest.mark.parametrize("start, end", [
    ("invalid", 2),
    (None, 2),
    (-1, 2),
])
def test_diarize_audio_rejects_invalid_timestamp_values(
    tmp_path, monkeypatch, start, end
):
    audio_file = tmp_path / "audio.wav"
    audio_file.write_bytes(b"audio")

    class FakeDiarization:
        def itertracks(self, yield_label=True):
            return iter([
                (
                    SimpleNamespace(start=start, end=end),
                    None,
                    "SPEAKER_00"
                )
            ])

    class FakePipeline:
        def __call__(self, audio_path):
            return SimpleNamespace(
                exclusive_speaker_diarization=FakeDiarization()
            )

    monkeypatch.setattr(
        diarization_service,
        "get_pipeline",
        lambda: FakePipeline()
    )

    with pytest.raises(diarization_service.DiarizationServiceError):
        diarization_service.diarize_audio(str(audio_file))
