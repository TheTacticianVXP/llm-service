# Extract structured user fields from free text via Claude,
# then validate with Pydantic.

import json
import os
import re
import urllib.error
import urllib.request
from typing import Annotated, Any

from pydantic import BaseModel, EmailStr, Field, StringConstraints, ValidationError

API_KEY = os.getenv("AI_CREDITS_API_KEY") or os.getenv("ANTHROPIC_API_KEY")
# OpenAI-compatible path — AICredits reliably supports tools + JSON here.
OPENAI_BASE_URL = os.getenv("AICREDITS_OPENAI_BASE_URL", "https://api.aicredits.in/v1")
MODEL = "anthropic/claude-haiku-4-5"

Username = Annotated[str, StringConstraints(min_length=3, max_length=20, pattern=r"^[a-zA-Z0-9_]+$")]
UserAge = Annotated[int, Field(ge=0, le=110)]


class ExtractedUser(BaseModel):
    """Loose schema for LLM output — plain types the model can fill reliably."""

    name: str
    age: int | None = None
    email: EmailStr | None = None


class User(BaseModel):
    """Strict domain model — validated after extraction."""

    name: Username
    age: UserAge
    email: EmailStr | None = None


EXTRACTION_PROMPT = (
    "Extract user profile fields from this text. "
    "For name, use a single username with underscores only (e.g. Vansh_Pahwa). "
    "If a field is not mentioned, omit it.\n\n"
    "Text: Hey there! Its a fine afternoon, isnt it? Would you like me to introudce myself? "
    "Surely, I am Vansh. I am an AI Engineer. I am a student of Computer Science and Engineering "
    "at the University of Delhi. I am a passionate about AI and Machine Learning. I am a quick learner "
    "and I am always looking for new challenges and opportunities to learn and grow. My last name is Pahwa. "
    "My email id where you can reach me at is vanshpahwa2002@gmail.com and i am 23 Years old"
)

if not API_KEY:
    raise SystemExit(
        "Missing API key. Export your AICredits sk- key before running:\n"
        "  export AI_CREDITS_API_KEY=sk-your-aicredits-key-here"
    )


def _strip_markdown_fences(text: str) -> str:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    return cleaned.strip()


def _parse_json_object(text: str) -> dict[str, Any]:
    """Find and parse a JSON object from model text (handles prose wrappers)."""
    cleaned = _strip_markdown_fences(text)
    try:
        payload = json.loads(cleaned)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
        if match is None:
            raise
        payload = json.loads(match.group())
    if not isinstance(payload, dict):
        raise ValueError("Expected a JSON object")
    return payload


def _post_chat_completion(body: dict[str, Any]) -> dict[str, Any]:
    """Call AICredits OpenAI-compatible /v1/chat/completions (stdlib only)."""
    request = urllib.request.Request(
        f"{OPENAI_BASE_URL}/chat/completions",
        data=json.dumps(body).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {API_KEY}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        error_body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Chat completion failed ({exc.code}): {error_body}") from exc


def _parse_openai_message(payload: dict[str, Any]) -> ExtractedUser:
    """Parse tool_calls or JSON content from an OpenAI-format response."""
    choices = payload.get("choices")
    if not choices:
        raise RuntimeError(f"No choices in response: {payload}")

    message: dict[str, Any] = choices[0].get("message") or {}
    tool_calls: list[dict[str, Any]] = message.get("tool_calls") or []

    for call in tool_calls:
        function = call.get("function") or {}
        if function.get("name") == "extract_user":
            arguments = function.get("arguments") or "{}"
            return ExtractedUser.model_validate(json.loads(arguments))

    content = message.get("content")
    if isinstance(content, str) and content.strip():
        return ExtractedUser.model_validate(_parse_json_object(content))

    raise RuntimeError(
        "No structured output in OpenAI-format response. "
        f"finish_reason={choices[0].get('finish_reason')!r}, message={message!r}"
    )


def extract_user_from_text(prompt: str) -> ExtractedUser:
    """
    Extract via AICredits OpenAI-compatible API.

    The native Anthropic Messages API through AICredits often sets stop_reason='tool_use'
    but omits tool_use blocks — tools work reliably on /v1/chat/completions instead.
    """
    tool_body: dict[str, Any] = {
        "model": MODEL,
        "max_tokens": 512,
        "temperature": 0,
        "messages": [
            {
                "role": "system",
                "content": "Extract user profile fields and call the extract_user tool.",
            },
            {"role": "user", "content": prompt},
        ],
        "tools": [
            {
                "type": "function",
                "function": {
                    "name": "extract_user",
                    "description": "Return extracted user profile fields from the text.",
                    "parameters": ExtractedUser.model_json_schema(),
                },
            }
        ],
        "tool_choice": {
            "type": "function",
            "function": {"name": "extract_user"},
        },
    }

    try:
        return _parse_openai_message(_post_chat_completion(tool_body))
    except (json.JSONDecodeError, ValueError, ValidationError, RuntimeError):
        # Fallback: JSON-only response without tools.
        json_body: dict[str, Any] = {
            "model": MODEL,
            "max_tokens": 512,
            "temperature": 0,
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "Extract user fields and respond with ONLY a JSON object. "
                        'Keys: "name" (string, underscores), "age" (integer or null), '
                        '"email" (string or null). No markdown, no explanation.'
                    ),
                },
                {"role": "user", "content": prompt},
            ],
        }
        return _parse_openai_message(_post_chat_completion(json_body))


try:
    extracted: ExtractedUser = extract_user_from_text(EXTRACTION_PROMPT)
    print("Extracted (LLM):", extracted.model_dump())

    user = User(name=extracted.name, age=extracted.age, email=extracted.email)
    print("Strict User:   ", user.model_dump())
except ValidationError as e:
    print("Pydantic validation failed:", e)
except RuntimeError as e:
    print("Structured extraction failed:", e)
