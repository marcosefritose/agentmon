"""User schemas for API requests and responses."""

from datetime import datetime

from pydantic import BaseModel, EmailStr

from app.models.user import UserRole


class UserBase(BaseModel):
    """Base user schema."""

    email: EmailStr


class UserCreate(UserBase):
    """Schema for creating a user."""

    password: str
    role: UserRole = UserRole.REVIEWER


class UserResponse(UserBase):
    """Schema for user response."""

    id: int
    role: UserRole
    created_at: datetime

    model_config = {"from_attributes": True}


class Token(BaseModel):
    """JWT token response."""

    access_token: str
    token_type: str = "bearer"


class TokenData(BaseModel):
    """Token payload data."""

    user_id: int | None = None


class LoginRequest(BaseModel):
    """Login request schema."""

    email: EmailStr
    password: str
