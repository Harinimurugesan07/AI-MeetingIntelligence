import json
from types import SimpleNamespace

import pytest

from app.services import llm_service as llm


# =====================================================
# JSON RESPONSE PARSING
# =====================================================

def test_parse_valid_json():
    result = llm.parse_json_response('{"summary": "Meeting completed"}')

    assert result == {"summary": "Meeting completed"}


def test_parse_json_inside_markdown_fence():
    response = '```json\n{"keywords": ["Python", "AI"]}\n```'

    result = llm.parse_json_response(response)

    assert result == {"keywords": ["Python", "AI"]}


def test_parse_json_with_surrounding_text():
    response = 'Here is the result: {"decisions": []} Thank you.'

    result = llm.parse_json_response(response)

    assert result == {"decisions": []}


@pytest.mark.parametrize("response", ["", "   ", "not valid json"])
def test_invalid_json_raises_error(response):
    with pytest.raises(llm.OllamaServiceError):
        llm.parse_json_response(response)


# =====================================================
# OLLAMA AVAILABILITY
# =====================================================

def test_ollama_ready_when_model_exists(monkeypatch):
    monkeypatch.setattr(
        llm.client,
        "list",
        lambda: SimpleNamespace(
            models=[SimpleNamespace(model=llm.MODEL_NAME)]
        ),
    )

    assert llm.ensure_ollama_ready() is None


def test_ollama_missing_model_raises_connection_error(monkeypatch):
    monkeypatch.setattr(
        llm.client,
        "list",
        lambda: SimpleNamespace(
            models=[SimpleNamespace(model="another-model")]
        ),
    )

    with pytest.raises(llm.OllamaConnectionError):
        llm.ensure_ollama_ready()


def test_ollama_connection_failure(monkeypatch):
    def mock_list():
        raise RuntimeError("Ollama unavailable")

    monkeypatch.setattr(llm.client, "list", mock_list)

    with pytest.raises(llm.OllamaConnectionError):
        llm.ensure_ollama_ready()


# =====================================================
# LLM REQUEST HANDLING
# =====================================================

def test_ask_llm_returns_response(monkeypatch):
    monkeypatch.setattr(llm, "ensure_ollama_ready", lambda: None)

    monkeypatch.setattr(
        llm.client,
        "chat",
        lambda **kwargs: {
            "message": {"content": "Meeting summary"}
        },
    )

    result = llm.ask_llm("Summarize this meeting")

    assert result == "Meeting summary"


def test_ask_llm_uses_json_mode(monkeypatch):
    monkeypatch.setattr(llm, "ensure_ollama_ready", lambda: None)

    captured = {}

    def mock_chat(**kwargs):
        captured.update(kwargs)
        return {"message": {"content": '{"items": []}'}}

    monkeypatch.setattr(llm.client, "chat", mock_chat)

    result = llm.ask_llm("Extract items", json_mode=True)

    assert result == '{"items": []}'
    assert captured["format"] == "json"


def test_ask_llm_rejects_empty_response(monkeypatch):
    monkeypatch.setattr(llm, "ensure_ollama_ready", lambda: None)

    monkeypatch.setattr(
        llm.client,
        "chat",
        lambda **kwargs: {"message": {"content": ""}},
    )

    with pytest.raises(llm.OllamaServiceError):
        llm.ask_llm("Generate summary")


# =====================================================
# EXTRACTED ITEM VALIDATION
# =====================================================

def test_validate_action_item_defaults():
    items = [
        {"task": "Prepare report"}
    ]

    result = llm._validate_extracted_items(
        items,
        "action_items",
        ("task", "person", "deadline"),
    )

    assert result == [
        {
            "task": "Prepare report",
            "person": "Team",
            "deadline": None,
        }
    ]


def test_validate_decision_defaults():
    items = [
        {"decision": "Use PostgreSQL"}
    ]

    result = llm._validate_extracted_items(
        items,
        "decisions",
        ("decision", "made_by"),
    )

    assert result == [
        {
            "decision": "Use PostgreSQL",
            "made_by": "Team",
        }
    ]


def test_validate_key_points():
    result = llm._validate_extracted_items(
        ["Project update", "Database migration"],
        "key_points",
    )

    assert result == ["Project update", "Database migration"]


def test_validate_key_points_rejects_invalid_item():
    with pytest.raises(llm.OllamaServiceError):
        llm._validate_extracted_items(
            ["Project update", ""],
            "key_points",
        )


# =====================================================
# DECISION EVIDENCE VALIDATION
# =====================================================

def test_decision_with_explicit_evidence():
    transcript = "We agreed to launch the project in June."

    items = [
        {
            "decision": "Launch the project in June",
            "made_by": "Team",
            "evidence": "We agreed to launch the project in June.",
        }
    ]

    result = llm._validate_decision_evidence(items, transcript)

    assert result == [
        {
            "decision": "Launch the project in June",
            "made_by": "Team",
        }
    ]


def test_decision_without_transcript_evidence_is_rejected():
    transcript = "We discussed the project launch."

    items = [
        {
            "decision": "Launch in June",
            "made_by": "Team",
            "evidence": "We agreed to launch in June.",
        }
    ]

    with pytest.raises(llm._UnsupportedDecisionError):
        llm._validate_decision_evidence(items, transcript)


# =====================================================
# EXTRACTION FUNCTIONS
# =====================================================

def test_extract_action_items_uses_structured_extraction(monkeypatch):
    captured = {}

    def mock_extract(prompt, field, schema, item_fields=(), item_validator=None):
        captured["field"] = field
        captured["schema"] = schema
        return [{"task": "Prepare report", "person": "Team", "deadline": None}]

    monkeypatch.setattr(llm, "_extract_json_list", mock_extract)

    result = llm.extract_action_items("Prepare the report.")

    assert captured["field"] == "action_items"
    assert result[0]["task"] == "Prepare report"


def test_extract_key_points_uses_structured_extraction(monkeypatch):
    def mock_extract(prompt, field, schema, item_fields=(), item_validator=None):
        assert field == "key_points"
        return ["Discussed project progress"]

    monkeypatch.setattr(llm, "_extract_json_list", mock_extract)

    result = llm.extract_key_points("The project is progressing.")

    assert result == ["Discussed project progress"]


# =====================================================
# COMPLETE MEETING ANALYSIS
# =====================================================

def test_analyze_empty_transcript():
    result = llm.analyze_transcript("")

    assert result == {
        "cleaned_transcript": "",
        "summary": "No usable transcript was available.",
        "keywords": [],
        "action_items": [],
        "decisions": [],
        "key_points": [],
    }


def test_analyze_transcript_calls_all_analysis_functions(monkeypatch):
    calls = []

    monkeypatch.setattr(
        llm, "clean_transcript",
        lambda text: calls.append("clean") or "Cleaned meeting transcript",
    )
    monkeypatch.setattr(
        llm, "summarize_transcript",
        lambda text: calls.append("summary") or "Meeting summary",
    )
    monkeypatch.setattr(
        llm, "extract_keywords",
        lambda text: calls.append("keywords") or ["Python"],
    )
    monkeypatch.setattr(
        llm, "extract_action_items",
        lambda text: calls.append("actions") or [],
    )
    monkeypatch.setattr(
        llm, "extract_decisions",
        lambda text: calls.append("decisions") or [],
    )
    monkeypatch.setattr(
        llm, "extract_key_points",
        lambda text: calls.append("key_points") or [],
    )

    result = llm.analyze_transcript(
        "The team discussed the project timeline and agreed on the launch plan."
    )

    assert result["cleaned_transcript"] == "Cleaned meeting transcript"
    assert result["summary"] == "Meeting summary"
    assert result["keywords"] == ["Python"]

    assert calls == [
        "clean",
        "summary",
        "keywords",
        "actions",
        "decisions",
        "key_points",
    ]


def test_analyze_short_transcript_skips_llm(monkeypatch):
    def unexpected_call(*args, **kwargs):
        raise AssertionError("LLM should not run for a short transcript")

    monkeypatch.setattr(llm, "clean_transcript", unexpected_call)

    result = llm.analyze_transcript("Launch approved.")

    assert result["summary"] == (
        "The transcript is too short for a reliable meeting summary."
    )
    assert result["action_items"] == []
    assert result["key_points"] == ["Launch approved."]


# =====================================================
# ADDITIONAL LLM EDGE-CASE TESTS
# =====================================================

@pytest.mark.parametrize(
    "item",
    [
        {"task": ""},
        {"task": "Prepare report", "person": ""},
        {"task": "Prepare report", "deadline": 123},
    ],
)
def test_validate_action_item_rejects_invalid_fields(item):
    with pytest.raises(llm.OllamaServiceError):
        llm._validate_extracted_items(
            [item],
            "action_items",
            ("task", "person", "deadline"),
        )


def test_decision_without_valid_evidence_is_rejected():
    transcript = "We discussed the project timeline."

    items = [
        {
            "decision": "Launch the project in June",
            "made_by": "Team",
            "evidence": "We agreed to launch the project in June.",
        }
    ]

    with pytest.raises(llm._UnsupportedDecisionError):
        llm._validate_decision_evidence(items, transcript)



# =====================================================
# LLM EXTRACTION RETRY TESTS
# =====================================================

def test_extract_json_list_retries_and_succeeds(monkeypatch):
    responses = iter([
        "invalid json",
        '{"key_points": ["Project progress discussed"]}',
    ])
    calls = []

    def mock_ask_llm(prompt, json_mode=False, json_schema=None):
        calls.append(prompt)
        return next(responses)

    monkeypatch.setattr(llm, "ask_llm", mock_ask_llm)

    result = llm._extract_json_list(
        "Extract key points",
        "key_points",
        {},
    )

    assert result == ["Project progress discussed"]
    assert len(calls) == 2


def test_extract_json_list_raises_after_two_failures(monkeypatch):
    calls = []

    def mock_ask_llm(prompt, json_mode=False, json_schema=None):
        calls.append(prompt)
        return "invalid json"

    monkeypatch.setattr(llm, "ask_llm", mock_ask_llm)

    with pytest.raises(llm.OllamaServiceError):
        llm._extract_json_list(
            "Extract key points",
            "key_points",
            {},
        )

    assert len(calls) == 2


def test_extract_json_list_retry_prompt_contains_error(monkeypatch):
    prompts = []

    def mock_ask_llm(prompt, json_mode=False, json_schema=None):
        prompts.append(prompt)

        if len(prompts) == 1:
            return '{"wrong_field": []}'

        return '{"key_points": ["Database migration"]}'

    monkeypatch.setattr(llm, "ask_llm", mock_ask_llm)

    result = llm._extract_json_list(
        "Extract key points",
        "key_points",
        {},
    )

    assert result == ["Database migration"]
    assert len(prompts) == 2
    assert "previous response was rejected" in prompts[1]
    assert "key_points" in prompts[1]

def test_extract_json_list_does_not_retry_connection_error(monkeypatch):
    calls = []

    def mock_ask_llm(prompt, json_mode=False, json_schema=None):
        calls.append(prompt)
        raise llm.OllamaConnectionError("Ollama unavailable")

    monkeypatch.setattr(llm, "ask_llm", mock_ask_llm)

    with pytest.raises(llm.OllamaConnectionError):
        llm._extract_json_list(
            "Extract key points",
            "key_points",
            {},
        )

    assert len(calls) == 1


@pytest.mark.parametrize(
    "response",
    [
        {},
        {"message": {}},
        {"message": {"content": None}},
        {"message": {"content": 123}},
    ],
)
def test_ask_llm_rejects_malformed_response(monkeypatch, response):
    monkeypatch.setattr(llm, "ensure_ollama_ready", lambda: None)
    monkeypatch.setattr(
        llm.client,
        "chat",
        lambda **kwargs: response,
    )

    with pytest.raises(llm.OllamaServiceError):
        llm.ask_llm("Generate meeting summary")