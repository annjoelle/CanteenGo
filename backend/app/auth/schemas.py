import re

from pydantic import BaseModel, Field, field_validator

from app.config import get_settings


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=1, max_length=200)


class SignupRequest(BaseModel):
    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=8, max_length=200)
    display_name: str = Field(min_length=2, max_length=120)
    student_number: str = Field(min_length=1, max_length=20)
    course: str | None = Field(default=None, max_length=120)

    @field_validator("email")
    @classmethod
    def _email(cls, v: str) -> str:
        v = v.strip()
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", v):
            raise ValueError("Enter a valid email address.")
        return v

    @field_validator("display_name")
    @classmethod
    def _name(cls, v: str) -> str:
        if len(v.strip()) < 2:
            raise ValueError("Enter your name.")
        return v.strip()

    @field_validator("student_number")
    @classmethod
    def _student_number(cls, v: str) -> str:
        v = v.strip()
        if not re.fullmatch(get_settings().student_number_pattern, v):
            raise ValueError("That doesn't look like a USTP student ID number.")
        return v


class AssignedStall(BaseModel):
    id: int
    slug: str
    name: str


class UserOut(BaseModel):
    id: int
    email: str
    display_name: str
    role: str
    course: str | None = None
    stalls: list[AssignedStall]


class SessionOut(BaseModel):
    user: UserOut
    csrf_token: str | None = None
