"""Request bodies for customer, reviewer, and admin authentication."""

from pydantic import BaseModel, Field, field_validator


class RegisterRequest(BaseModel):
    user_name: str = Field(min_length=1, max_length=100)
    user_email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=8)

    @field_validator("user_name", "user_email")
    @classmethod
    def trim_text(cls, value: str) -> str:
        """Remove outer whitespace from account fields."""
        value = value.strip()
        if not value:
            raise ValueError("This field cannot be empty")
        return value

    @field_validator("user_email")
    @classmethod
    def check_email(cls, value: str) -> str:
        """Normalize and check a basic email address."""
        value = value.lower()
        if value.count("@") != 1 or "." not in value.split("@", 1)[1] or " " in value:
            raise ValueError("Invalid email address")
        return value


class LoginRequest(BaseModel):
    user_name: str
    password: str


class RefreshRequest(BaseModel):
    refresh_token: str
