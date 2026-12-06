from typing import Literal
from pydantic import BaseModel, Field

class DemoSessionRequest(BaseModel):
    role: Literal["teacher", "student"]
    user_id: int | None = Field(default=None, ge=1)

class DemoIdentity(BaseModel):
    user_id: int
    display_name: str
    role: Literal["teacher", "student"]
    grade_level: int | None = None

class DemoSessionResponse(BaseModel):
    demo_mode: bool = True
    user_id: int
    display_name: str
    role: Literal["teacher", "student"]
    grade_level: int | None = None
