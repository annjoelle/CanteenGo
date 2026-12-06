from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=1, max_length=200)


class AssignedStall(BaseModel):
    id: int
    slug: str
    name: str


class UserOut(BaseModel):
    id: int
    email: str
    display_name: str
    role: str
    stalls: list[AssignedStall]


class SessionOut(BaseModel):
    user: UserOut
    csrf_token: str | None = None
