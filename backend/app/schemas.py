from pydantic import BaseModel, EmailStr, Field
from typing import Optional

class RegisterIn(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=120)
    password: str = Field(min_length=8, max_length=128)
class LoginIn(BaseModel):
    email: EmailStr
    password: str
class WorkspaceIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    kind: str = "team"
class MemoryIn(BaseModel):
    workspace_id: int
    title: str = Field(min_length=1, max_length=240)
    content: str = Field(min_length=1)
    tags: list[str] = []
class MemoryUpdate(BaseModel):
    title: Optional[str] = None
    content: Optional[str] = None
    tags: Optional[list[str]] = None
class RecallIn(BaseModel):
    workspace_id: int
    question: str = Field(min_length=3, max_length=2000)
class InviteIn(BaseModel):
    workspace_id: int
    email: EmailStr
    role: str = "member"
