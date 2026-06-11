# Build a script that defines a couple of Pydantic models and validates both well-formed and
# deliberately broken input, so you see how validation errors behave.

from typing import Annotated
from pydantic import BaseModel, EmailStr, Field, ValidationError, StringConstraints
import os

API_KEY = os.getenv("AI_CREDITS_API_KEY") or os.getenv("ANTHROPIC_API_KEY")
BASE_URL = os.getenv("ANTHROPIC_BASE_URL", "https://api.aicredits.in")
# from openai import OpenAI

# client = OpenAI(
#     base_url="https://api.aicredits.in/v1",
#     api_key=API_KEY,
# )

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

with client.messages.stream(
    model="claude-haiku-4-5",
    max_tokens=512,
    messages=[
        {"role": "user", "content": "Hello! What can you do?"}
    ],
) as stream:
    for text in stream.text_stream:
        print(text, end="", flush=True)
# EQUIVALENT To: 
# stream = client.messages.stream(...)
# stream.__enter__()
# try:
#     for text in stream.text_stream:
#         print(text, end="", flush=True)
# finally:
#     stream.__exit__(...)  # always runs — closes the stream


