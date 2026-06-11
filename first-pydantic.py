# Build a script that defines a couple of Pydantic models and validates both well-formed and
# deliberately broken input, so you see how validation errors behave.

from typing import Annotated

from pydantic import BaseModel, EmailStr, Field, ValidationError, StringConstraints

# reusable custom types
Username = Annotated[str, StringConstraints(min_length=3, max_length=20, pattern=r"^[a-zA-Z0-9_]+$")]
UserAge = Annotated[int, Field(ge=0, le=110)]

class User(BaseModel):
    name: Username
    age: UserAge
    email: EmailStr | None = None # Optional Email

# Well-formed input 
good = User(name="Vansh_Pahwa", age=23, email="vanshpahwa2002@gmail.com")
print(good)

# Broken Input
try:
    bad = User(name="Vansh Pahwa", age=130, email="vanshpahwa2002gmail.com")
except ValidationError as e:
    print("Validation Error")
