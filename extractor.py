"""LLM-powered extraction of structured notes from a transcript."""

import json
import os
import re
from pathlib import Path

import anthropic
from dotenv import load_dotenv

# Load ANTHROPIC_API_KEY from a .env file in the project root (if present)
load_dotenv(Path(__file__).parent / ".env")

# Model used for note extraction
MODEL = "claude-sonnet-5"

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


def _validate_extraction_result(data: dict) -> dict:
    """Validate the parsed JSON response and normalize its shape."""
    required_keys = {"summary", "simplified_summary", "action_items"}
    missing = required_keys - data.keys()
    if missing:
        raise ExtractionError(
            f"The model response was missing fields: {', '.join(sorted(missing))}"
        )

    if not isinstance(data["summary"], str) or not data["summary"].strip():
        raise ExtractionError("The model returned an invalid summary.")

    if not isinstance(data["simplified_summary"], str) or not data["simplified_summary"].strip():
        raise ExtractionError("The model returned an invalid simplified_summary.")

    if not isinstance(data["action_items"], list):
        raise ExtractionError("The model returned action_items in an unexpected format.")

    validated_items = []
    for idx, item in enumerate(data["action_items"]):
        if not isinstance(item, dict):
            raise ExtractionError(
                f"action_items[{idx}] must be an object with task, owner, and due_date."
            )

        task = item.get("task")
        if not isinstance(task, str) or not task.strip():
            raise ExtractionError(
                f"action_items[{idx}].task must be a non-empty string."
            )

        owner = item.get("owner")
        due_date = item.get("due_date")

        if owner is not None and not isinstance(owner, str):
            raise ExtractionError(
                f"action_items[{idx}].owner must be a string or null."
            )

        if due_date is not None and not isinstance(due_date, str):
            raise ExtractionError(
                f"action_items[{idx}].due_date must be a string or null."
            )

        validated_items.append(
            {
                "task": task.strip(),
                "owner": owner.strip() if isinstance(owner, str) and owner.strip() else None,
                "due_date": due_date.strip() if isinstance(due_date, str) and due_date.strip() else None,
            }
        )

    return {
        "summary": data["summary"].strip(),
        "simplified_summary": data["simplified_summary"].strip(),
        "action_items": validated_items,
    }


def _extract_text_from_message(message: object) -> str:
    """Turn an Anthropic Message response into text for JSON parsing."""
    content = None

    if hasattr(message, "content"):
        content = message.content
    elif isinstance(message, dict):
        content = message.get("content")

    if content is None:
        raise ExtractionError("The model returned an unexpected response format.")

    text_parts = []
    for block in content:
        if isinstance(block, dict):
            if block.get("type") == "text":
                text_parts.append(block.get("text", ""))
        else:
            block_type = getattr(block, "type", None)
            if block_type == "text":
                text_parts.append(getattr(block, "text", ""))
            elif hasattr(block, "to_dict"):
                block_dict = block.to_dict()
                if block_dict.get("type") == "text":
                    text_parts.append(block_dict.get("text", ""))

    return "".join(text_parts).strip()


def _parse_json_response(raw_text: str) -> dict:
    """Parse the model response as JSON with helpful errors."""
    cleaned = _strip_code_fences(raw_text)

    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        raise ExtractionError(
            "The model returned invalid JSON. Please try again."
        ) from exc

    return _validate_extraction_result(data)


def _build_prompt(transcript: str) -> str:
    """Append the transcript without str.format (JSON braces break .format())."""
    return EXTRACTION_PROMPT + transcript


def _format_api_error(exc: Exception) -> str:
    """Turn an Anthropic SDK error into a readable message."""
    message = getattr(exc, "message", None)
    if message:
        return str(message)
    return str(exc) or exc.__class__.__name__


def extract_notes(transcript: str) -> dict:
    """
    Call the Anthropic API to extract structured notes from a transcript.

    Returns a dict with keys: summary, simplified_summary, action_items.
    Raises ExtractionError for user-friendly failures.
    """
    api_key = (os.environ.get("ANTHROPIC_API_KEY") or "").strip()
    if not api_key or api_key == "your-api-key-here":
        raise ExtractionError(
            "ANTHROPIC_API_KEY is not set. Copy .env.example to .env and add your key."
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
                    "content": _build_prompt(transcript),
                }
            ],
        )
    except anthropic.AuthenticationError as exc:
        raise ExtractionError(
            "Authentication failed. Check that your ANTHROPIC_API_KEY is correct."
        ) from exc
    except anthropic.NotFoundError as exc:
        raise ExtractionError(
            f"Model not found ({MODEL}). {_format_api_error(exc)}"
        ) from exc
    except anthropic.RateLimitError as exc:
        raise ExtractionError(
            f"Rate limit reached. Please wait and try again. {_format_api_error(exc)}"
        ) from exc
    except anthropic.APIError as exc:
        raise ExtractionError(
            f"API request failed: {_format_api_error(exc)}"
        ) from exc

    # Collect text blocks from the response
    raw_text = _extract_text_from_message(message)

    return _parse_json_response(raw_text)
