from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class RegisterIn(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=1, max_length=120)
    password: str = Field(min_length=8, max_length=128)
    timezone: str = "Asia/Karachi"


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class GoogleLoginIn(BaseModel):
    id_token: str


class ChangePasswordIn(BaseModel):
    current_password: str
    new_password: str = Field(min_length=8, max_length=128)


class ForgotPasswordIn(BaseModel):
    email: EmailStr


class ResetPasswordIn(BaseModel):
    token: str
    new_password: str = Field(min_length=8, max_length=128)


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: EmailStr
    full_name: str
    timezone: str
    total_points: int
    current_streak: int
    longest_streak: int


class ProfileOut(BaseModel):
    """What the profile page needs: identity + points + (live) streak + level."""

    id: int
    email: EmailStr
    full_name: str
    timezone: str
    total_points: int
    current_streak: int       # already corrected: 0 if the streak is broken
    longest_streak: int
    active_today: bool        # earned at least one point today
    difficulty_level: int     # 1..5, drives MCQ difficulty
    level_name: str
    created_at: datetime


class ProfileUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=1, max_length=120)
    timezone: str | None = None
