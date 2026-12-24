import json
import os
import re

import ollama

MODEL_NAME = os.getenv("OLLAMA_MODEL", "llama3.2:3b")
OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://127.0.0.1:11434")
OLLAMA_TIMEOUT = int(os.getenv("OLLAMA_TIMEOUT", "300"))
SHORT_TRANSCRIPT_WORDS = int(os.getenv("SHORT_TRANSCRIPT_WORDS", "12"))

client = ollama.Client(
    host=OLLAMA_HOST,
    timeout=OLLAMA_TIMEOUT
)


class OllamaServiceError(RuntimeError):
    status_code = 502


class OllamaConnectionError(OllamaServiceError):
    status_code = 503


class _UnsupportedDecisionError(OllamaServiceError):
    def __init__(self, message, validated_decisions):
        super().__init__(message)
        self.validated_decisions = validated_decisions


DECISION_SCHEMA = {
    "type": "object",
    "properties": {
        "decisions": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "decision": {"type": "string"},
                    "made_by": {"type": "string"},
                    "evidence": {"type": "string"}
                },
                "required": ["decision", "made_by", "evidence"],
                "additionalProperties": False
            }
        }
    },
    "required": ["decisions"],
    "additionalProperties": False
}

ACTION_ITEM_SCHEMA = {
    "type": "object",
    "properties": {
        "action_items": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "task": {"type": "string"},
                    "person": {"type": "string"},
                    "deadline": {"type": "string"}
                },
                "required": ["task", "person", "deadline"],
                "additionalProperties": False
            }
        }
    },
    "required": ["action_items"],
    "additionalProperties": False
}

KEY_POINTS_SCHEMA = {
    "type": "object",
    "properties": {
        "key_points": {
            "type": "array",
            "items": {"type": "string"}
        }
    },
    "required": ["key_points"],
    "additionalProperties": False
}


def ensure_ollama_ready():
    try:
        response = client.list()
    except Exception as exc:
        raise OllamaConnectionError(
            "Ollama is unavailable at http://127.0.0.1:11434. "
            "Start the Ollama service and try again."
        ) from exc

    models = getattr(response, "models", None)
    if not isinstance(models, list):
        raise OllamaConnectionError("Ollama returned an invalid model list")

    installed_names = set()
    for model in models:
        name = getattr(model, "model", None) or getattr(model, "name", None)
        if isinstance(name, str):
            installed_names.add(name)

    if MODEL_NAME not in installed_names:
        raise OllamaConnectionError(
            f"Ollama model '{MODEL_NAME}' is not installed. "
            f"Install it with 'ollama pull {MODEL_NAME}'."
        )


# =====================================================
# OLLAMA CONNECTION
# =====================================================

def ask_llm(prompt: str, json_mode: bool = False, json_schema=None) -> str:
    """
    Send a prompt to the local Ollama LLM.

    Args:
        prompt: Input prompt for the model.
        json_mode: Request JSON-formatted output.

    Returns:
        Generated response as a string.
    """

    kwargs = {
        "model": MODEL_NAME,
        "messages": [
            {
                "role": "user",
                "content": prompt
            }
        ]
    }

    if json_schema is not None:
        kwargs["format"] = json_schema
    elif json_mode:
        kwargs["format"] = "json"

    ensure_ollama_ready()

    try:
        response = client.chat(**kwargs)
    except Exception as exc:
        raise OllamaConnectionError(
            f"Ollama request failed for model '{MODEL_NAME}': {exc}"
        ) from exc

    message = getattr(response, "message", None)
    content = getattr(message, "content", None)

    if content is None and isinstance(response, dict):
        message = response.get("message")
        if isinstance(message, dict):
            content = message.get("content")

    if not isinstance(content, str):
        raise OllamaServiceError(
            f"Ollama returned an invalid response for model '{MODEL_NAME}'"
        )

    content = content.strip()
    if not content:
        raise OllamaServiceError(
            f"Ollama returned an empty response for model '{MODEL_NAME}'"
        )

    return content


# =====================================================
# JSON PARSER
# =====================================================

def parse_json_response(result: str):
    """
    Safely parse JSON returned by Ollama.
    """

    if not isinstance(result, str) or not result.strip():
        raise OllamaServiceError("Ollama returned an empty JSON response")

    result = re.sub(r"```(?:json)?", "", result, flags=re.IGNORECASE).strip()
    decoder = json.JSONDecoder()
    parse_error = None

    for index, character in enumerate(result):
        if character not in "{[":
            continue
        try:
            parsed, _ = decoder.raw_decode(result[index:])
        except json.JSONDecodeError as exc:
            parse_error = exc
            continue
        if isinstance(parsed, (dict, list)):
            return parsed

    detail = f": {parse_error}" if parse_error else ""
    raise OllamaServiceError(f"Ollama returned invalid JSON{detail}")


def _extract_json_list(prompt, field, schema, item_fields=(), item_validator=None):
    """Request a JSON array, retrying once when the response violates its contract."""

    last_error = None
    for attempt in range(2):
        attempt_prompt = prompt
        if attempt:
            attempt_prompt += (
                f"\n\nYour previous response was rejected: {last_error}. "
                + f"Return exactly one JSON object with a top-level '{field}' array. "
                + "Re-evaluate the transcript and fix the specific issue. "
                + "Use only information explicitly stated in the transcript. "
                + "Do not add explanations or markdown."
            )
        result = ask_llm(attempt_prompt, json_mode=True, json_schema=schema)
        try:
            parsed = parse_json_response(result)
            if isinstance(parsed, list):
                items = parsed
            elif isinstance(parsed, dict) and field in parsed:
                items = parsed[field]
                if isinstance(items, dict):
                    items = [items]
                elif isinstance(items, str) and items.strip() and field == "key_points":
                    items = [items]
            elif (
                isinstance(parsed, dict)
                and item_fields
                and any(key in parsed for key in item_fields)
            ):
                items = [parsed]
            else:
                raise OllamaServiceError(
                    f"Ollama {field} JSON is missing the {field} field"
                )

            if not isinstance(items, list):
                raise OllamaServiceError(
                    f"Ollama {field} JSON has a non-array {field} value"
                )
            validated = _validate_extracted_items(items, field, item_fields)
            if item_validator is not None:
                validated = item_validator(validated)
            return validated
        except OllamaConnectionError:
            raise
        except OllamaServiceError as exc:
            last_error = exc

    if field == "decisions" and isinstance(last_error, _UnsupportedDecisionError):
        return last_error.validated_decisions

    raise OllamaServiceError(
        f"Ollama returned an invalid {field} response after one retry: {last_error}"
    ) from last_error


def _validate_extracted_items(items, field, item_fields=()):
    validated = []

    for item in items:
        if field == "key_points":
            if not isinstance(item, str) or not item.strip():
                raise OllamaServiceError(
                    "Ollama returned an invalid key point"
                )
            validated.append(item.strip())
            continue

        if not isinstance(item, dict):
            raise OllamaServiceError(
                f"Ollama returned an invalid {field} object"
            )

        normalized = dict(item)

        if field == "decisions" and isinstance(
            normalized.get("decision"), str
        ):
            normalized.setdefault("made_by", "Team")

        if field == "action_items" and isinstance(
            normalized.get("task"), str
        ):
            normalized.setdefault("person", "Team")
            normalized.setdefault("deadline", None)

        required_fields = item_fields

        if field == "action_items":
            required_fields = tuple(
                key for key in item_fields
                if key != "deadline"
            )

            deadline = normalized.get("deadline")

            if deadline is not None:
                if not isinstance(deadline, str):
                    raise OllamaServiceError(
                        "Ollama action item has an invalid deadline"
                    )

                normalized["deadline"] = deadline.strip() or None

        if not all(
            isinstance(normalized.get(key), str)
            and normalized[key].strip()
            for key in required_fields
        ):
            expected = " or ".join(required_fields)
            raise OllamaServiceError(
                f"Ollama {field} item is missing required fields: "
                f"{expected}"
            )

        validated.append(normalized)

    return validated


def _validate_decision_evidence(items, transcript):
    normalized_transcript = " ".join(transcript.casefold().split())
    confirmation = re.compile(
        r"\b(agree(?:d|ment)?|decid(?:e|ed|ing)|chose|choose|chosen|"
        r"select(?:ed)?|approv(?:e|ed|al)|confirm(?:ed)?|"
        r"will proceed|go with|going with|move forward with|settle(?:d)? on|"
        r"that is the decision|that's the decision|finaliz(?:e|ed))\b",
        re.IGNORECASE
    )
    validated = []
    unsupported_reason = None

    for item in items:
        evidence = item.get("evidence")
        if not isinstance(evidence, str) or not evidence.strip():
            raise OllamaServiceError(
                "Ollama decision is missing transcript evidence"
            )

        normalized_evidence = " ".join(evidence.casefold().split())
        if normalized_evidence not in normalized_transcript:
            unsupported_reason = "Ollama decision evidence is not present in the transcript"
            continue
        if not confirmation.search(evidence):
            unsupported_reason = (
                "Ollama decision evidence does not show explicit agreement or approval"
            )
            continue

        validated.append({
            "decision": item["decision"],
            "made_by": item["made_by"]
        })

    if unsupported_reason:
        raise _UnsupportedDecisionError(unsupported_reason, validated)

    return validated


# =====================================================
# TRANSCRIPT CLEANING
# =====================================================

def clean_transcript(text: str) -> str:
    """
    Clean transcript while preserving original meaning.
    """

    prompt = f"""
You are a professional transcript editor.

Clean the following speech transcript.

Rules:
- Correct grammar and spelling only when necessary.
- Add punctuation.
- Remove obvious filler words such as um, uh and er
  when they do not affect meaning.
- Preserve the speaker's original wording and meaning.
- Do not rewrite casual words into formal words.
- Do not add information.
- Do not remove meaningful information.
- Do not explain your changes.
- Return only the cleaned transcript.

Transcript:
{text}
"""

    result = ask_llm(prompt)

    prefixes = [
        "Cleaned transcript:",
        "Here is the cleaned transcript:",
        "Here is the cleaned transcript"
    ]

    for prefix in prefixes:
        if result.lower().startswith(prefix.lower()):
            result = result[len(prefix):].strip()

    return result


# =====================================================
# MEETING SUMMARY
# =====================================================

def summarize_transcript(text: str) -> str:
    """
    Generate an intelligent meeting summary.
    """

    prompt = f"""
You are an AI meeting intelligence assistant.

Summarize the following meeting transcript.

Rules:
- Include the main purpose of the meeting.
- Include important discussion points.
- Include important outcomes.
- Mention confirmed decisions.
- Do not invent information.
- Do not add assumptions.
- Keep the summary concise and professional.
- Return only the summary.

Transcript:
{text}
"""

    return ask_llm(prompt)


# =====================================================
# KEYWORD EXTRACTION
# =====================================================

def extract_keywords(text: str) -> list:
    """
    Extract important meeting keywords.
    """

    prompt = f"""
Extract 5 to 10 important keywords from this transcript.

Rules:
- Return only comma-separated keywords.
- Avoid common words.
- Do not add explanations.
- Do not invent topics.

Transcript:
{text}
"""

    result = ask_llm(prompt)

    return [
        keyword.strip()
        for keyword in result.split(",")
        if keyword.strip()
    ]


# =====================================================
# ACTION ITEM EXTRACTION
# =====================================================

def extract_action_items(text: str) -> list:
    """
    Extract assigned tasks, responsible people and deadlines.
    """

    prompt = f"""
You are a professional meeting intelligence assistant.

Extract only explicitly assigned tasks or commitments
from this meeting transcript.

Return JSON in exactly this structure:

{{
    "action_items": [
        {{
            "task": "task description",
            "person": "responsible person",
            "deadline": "deadline or None"
        }}
    ]
}}

Rules:
- Extract tasks explicitly assigned or committed to.
- Do not convert general meeting decisions into tasks.
- Do not invent tasks.
- Do not invent people.
- Do not invent deadlines.
- Use Team if the responsible person is unclear.
- Use None if no deadline is mentioned.
- Return an empty array if no action items exist.
- Return valid JSON only.

Transcript:
{text}
"""

    return _extract_json_list(
        prompt,
        "action_items",
        ACTION_ITEM_SCHEMA,
        ("task", "person", "deadline")
    )


# =====================================================
# DECISION EXTRACTION
# =====================================================

def extract_decisions(text: str) -> list:
    """
    Extract confirmed meeting decisions.
    """

    prompt = f"""
You are a professional meeting intelligence assistant.

Extract only decisions that the speakers explicitly agree to or confirm in
this meeting. A suggestion, option under consideration, request, tentative
plan, or proposed next step is not a decision unless the transcript shows
clear agreement or approval.

Return JSON in exactly this structure:

{{
    "decisions": [
        {{
            "decision": "decision description",
            "made_by": "person or Team",
            "evidence": "exact quote showing explicit agreement"
        }}
    ]
}}

Example: â€œWe could consider moving the launch to Juneâ€ is only a proposal;
when no one approves it, return {{"decisions": []}}.

Rules:
- Extract confirmed decisions only.
- Require an explicit agreement, approval, or selection in the transcript.
- Do not treat proposals, discussion, or requests for more information as decisions.
- Do not include suggestions as decisions.
- Do not confuse action items with decisions.
- Do not invent decisions.
- Do not invent people.
- Use Team if the decision maker is unclear.
- Include an exact, verbatim transcript quote showing the explicit agreement.
- Do not return an item unless its evidence quote is present in the transcript
    and clearly shows agreement, approval, or a final selection.
- Return an empty array if no decisions exist.
- Return valid JSON only.

Transcript:
{text}
"""

    return _extract_json_list(
        prompt,
        "decisions",
        DECISION_SCHEMA,
        ("decision", "made_by"),
        lambda items: _validate_decision_evidence(items, text)
    )


# =====================================================
# KEY DISCUSSION POINTS
# =====================================================


def extract_key_points(text: str) -> list:
    """
    Extract important discussion points without inventing information.
    """

    prompt = f"""
You are a professional AI meeting intelligence assistant.

Identify the most important discussion points from the transcript.

Return JSON in exactly this structure:

{{
    "key_points": [
        "discussion point 1",
        "discussion point 2"
    ]
}}

Rules:
- Extract only information explicitly stated by speakers.
- Include important topics and project updates.
- Include problems or challenges only when explicitly discussed.
- Do not infer risks, conflicts, delays, or issues.
- Do not convert deadlines into problems.
- Do not invent information or assumptions.
- Avoid duplicate points.
- Return an empty array if no useful points exist.
- Return valid JSON only.

Transcript:
{text}
"""

    return _extract_json_list(
        prompt,
        "key_points",
        KEY_POINTS_SCHEMA
    )



# =====================================================
# COMPLETE MEETING INTELLIGENCE ANALYSIS
# =====================================================

def analyze_transcript(text: str) -> dict:
    """
    Perform complete AI-powered meeting analysis.

    Returns:
        cleaned_transcript
        summary
        keywords
        action_items
        decisions
        key_points
    """

    cleaned_input = text.strip() if isinstance(text, str) else ""

    if not cleaned_input:
        return {
            "cleaned_transcript": "",
            "summary": "No usable transcript was available.",
            "keywords": [],
            "action_items": [],
            "decisions": [],
            "key_points": []
        }

    word_count = len(cleaned_input.split())
    if word_count < SHORT_TRANSCRIPT_WORDS:
        return {
            "cleaned_transcript": cleaned_input,
            "summary": "The transcript is too short for a reliable meeting summary.",
            "keywords": [],
            "action_items": [],
            "decisions": [],
            "key_points": [cleaned_input]
        }

    # 1. Clean transcript
    cleaned = clean_transcript(text)

    # Use original text if cleaning returns an empty result
    if not cleaned:
        cleaned = text.strip()

    # 2. Generate summary
    summary = summarize_transcript(cleaned)

    # 3. Extract keywords
    keywords = extract_keywords(cleaned)

    # 4. Extract action items
    action_items = extract_action_items(cleaned)

    # 5. Extract decisions
    decisions = extract_decisions(cleaned)

    # 6. Extract key discussion points
    key_points = extract_key_points(cleaned)

    action_items = [
        {
            "task": item["task"],
            "person": item.get("person") or "Team",
            "deadline": item.get("deadline") or None,
            "status": "Pending"
        }
        for item in action_items
    ]

    return {
        "cleaned_transcript": cleaned,
        "summary": summary,
        "keywords": keywords,
        "action_items": action_items,
        "decisions": decisions,
        "key_points": key_points
    }

