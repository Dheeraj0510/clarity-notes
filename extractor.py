"""LLM-powered extraction of structured notes from a transcript."""

import json
import os
import re

import anthropic

# Model used for note extraction
MODEL = "claude-sonnet-4-20250514"

EXTRACTION_PROMPT = """You are a helpful assistant that turns lecture or meeting transcripts into clear, structured notes.

Read the transcript below and return ONLY valid JSON — no markdown, no code fences, no extra text.

Use this exact JSON shape:
{
  "summary": "string, 3-5 sentences summarizing the main points",
  "simplified_summary": "string using short sentences and plain vocabulary, written for someone with ADHD or a non-native English speaker",
  "action_items": [
    {"task": "string", "owner": "string or null", "due_date": "string or null"}
  ]
}

If there are no action items, return an empty array for "action_items".

TRANSCRIPT:
{transcript}
"""


class ExtractionError(Exception):
    """Raised when note extraction fails for a user-facing reason."""


def _strip_code_fences(text: str) -> str:
    """Remove markdown ```json ... ``` wrappers if the model added them."""
    text = text.strip()
    # Match ```json ... ``` or ``` ... ```
    fenced = re.match(r"^```(?:json)?\s*\n?(.*?)\n?```$", text, re.DOTALL | re.IGNORECASE)
    if fenced:
        return fenced.group(1).strip()
    return text


def _parse_json_response(raw_text: str) -> dict:
    """Parse the model response as JSON with helpful errors."""
    cleaned = _strip_code_fences(raw_text)

    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        raise ExtractionError(
            "The model returned invalid JSON. Please try again."
        ) from exc

    required_keys = {"summary", "simplified_summary", "action_items"}
    missing = required_keys - data.keys()
    if missing:
        raise ExtractionError(
            f"The model response was missing fields: {', '.join(sorted(missing))}"
        )

    if not isinstance(data["action_items"], list):
        raise ExtractionError("The model returned action_items in an unexpected format.")

    return data


def extract_notes(transcript: str) -> dict:
    """
    Call the Anthropic API to extract structured notes from a transcript.

    Returns a dict with keys: summary, simplified_summary, action_items.
    Raises ExtractionError for user-friendly failures.
    """
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        raise ExtractionError(
            "ANTHROPIC_API_KEY is not set. Add it to your environment before generating notes."
        )

    transcript = transcript.strip()
    if not transcript:
        raise ExtractionError("Please paste or upload a transcript before generating notes.")

    client = anthropic.Anthropic(api_key=api_key)

    try:
        message = client.messages.create(
            model=MODEL,
            max_tokens=2048,
            messages=[
                {
                    "role": "user",
                    "content": EXTRACTION_PROMPT.format(transcript=transcript),
                }
            ],
        )
    except anthropic.AuthenticationError as exc:
        raise ExtractionError(
            "Authentication failed. Check that your ANTHROPIC_API_KEY is correct."
        ) from exc
    except anthropic.APIError as exc:
        raise ExtractionError(
            f"API request failed: {exc.message if hasattr(exc, 'message') else exc}"
        ) from exc

    # Collect text blocks from the response
    raw_text = "".join(
        block.text for block in message.content if block.type == "text"
    )

    return _parse_json_response(raw_text)
