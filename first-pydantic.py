# Build a script that defines a couple of Pydantic models and validates both well-formed and
# deliberately broken input, so you see how validation errors behave.

from typing import Annotated
from pydantic import BaseModel, EmailStr, Field, ValidationError, StringConstraints
import os
import sys

API_KEY = os.getenv("AI_CREDITS_API_KEY") or os.getenv("ANTHROPIC_API_KEY")
BASE_URL = os.getenv("ANTHROPIC_BASE_URL", "https://api.aicredits.in")

# reusable custom types
Username = Annotated[str, StringConstraints(min_length=3, max_length=20, pattern=r"^[a-zA-Z0-9_]+$")]
UserAge = Annotated[int, Field(ge=0, le=110)]

class User(BaseModel):
    name: Username
    age: UserAge
    email: EmailStr | None = None # Optional Email

# # Well-formed input 
# good = User(name="Vansh_Pahwa", age=23, email="vanshpahwa2002@gmail.com")
# print(good)

# # Broken Input
# try:
#     bad = User(name="Vansh Pahwa", age=130, email="vanshpahwa2002gmail.com")
# except ValidationError as e:
#     print("Validation Error")


import anthropic

if not API_KEY:
    raise SystemExit(
        "Missing API key. Export your AICredits sk- key before running:\n"
        "  export AI_CREDITS_API_KEY=sk-your-aicredits-key-here"
    )

# AICredits expects Authorization: Bearer (auth_token), not X-Api-Key (api_key).
client = anthropic.Anthropic(
    base_url=BASE_URL,
    auth_token=API_KEY,
)

# Flush each chunk immediately — helps IDE terminals that buffer stdout.
sys.stdout.reconfigure(line_buffering=True)

# Temporary: set False once you've confirmed chunks arrive incrementally.
DEBUG_STREAM_CHUNKS: bool = True

with client.messages.stream(
    model="claude-haiku-4-5",
    max_tokens=512,
    messages=[
        {"role": "user", "content": "Hello! What can you do?"}
    ],
) as stream:
    for event in stream:
        if event.type == "content_block_delta" and event.delta.type == "text_delta":
            if DEBUG_STREAM_CHUNKS:
                sys.stderr.write("[chunk] ")
                sys.stderr.flush()
            sys.stdout.write(event.delta.text)
            sys.stdout.flush()

print()


