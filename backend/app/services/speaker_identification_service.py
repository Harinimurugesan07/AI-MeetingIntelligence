import re


def extract_speaker_names(text: str) -> list:
    """
    Extract names only when explicitly mentioned in the transcript.
    """

    names = []

    patterns = [
        r"\bI'm ([A-Z][a-z]+)",
        r"\bI am ([A-Z][a-z]+)",
        r"\bmy name is ([A-Z][a-z]+)",
        r"\bthis is ([A-Z][a-z]+)",
    ]

    for pattern in patterns:
        matches = re.findall(pattern, text)

        for name in matches:
            if name not in names:
                names.append(name)

    return names


def assign_speaker_names(speaker_transcript, names):
    """
    Assign names only when the speaker transcript provides
    explicit evidence.

    If identity cannot be determined safely, keep the
    original Speaker label.
    """

    # If no names were explicitly detected,
    # don't change anything.
    if not names:
        return speaker_transcript

    # Get unique speakers in appearance order
    speakers = []

    for segment in speaker_transcript:
        speaker = segment["speaker"]

        if speaker not in speakers:
            speakers.append(speaker)

    # IMPORTANT:
    # Do not blindly map names to speakers.
    #
    # At this stage, we only assign a name when the
    # introduction occurs inside a segment belonging
    # to that speaker.

    speaker_map = {}

    for segment in speaker_transcript:

        speaker = segment["speaker"]
        text = segment["text"]

        patterns = [
            r"\bI'm ([A-Z][a-z]+)",
            r"\bI am ([A-Z][a-z]+)",
            r"\bmy name is ([A-Z][a-z]+)",
            r"\bthis is ([A-Z][a-z]+)",
        ]

        for pattern in patterns:

            matches = re.findall(pattern, text)

            for name in matches:

                if name in names:
                    speaker_map[speaker] = name

    # Apply only confirmed mappings
    for segment in speaker_transcript:

        speaker = segment["speaker"]

        if speaker in speaker_map:
            segment["speaker"] = speaker_map[speaker]

    return speaker_transcript