from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

Category = Literal["deliverable", "feature", "constraint", "date", "responsibility"]
ItemLabel = Literal["Confirmed", "Unclear", "Missing"]
ModelItemLabel = Literal["Confirmed", "Unclear"]
ReviewMode = Literal["ai", "rules"]


class ReviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str = Field(..., min_length=10, max_length=5000)

    @field_validator("text")
    @classmethod
    def reject_blank_text(cls, value: str) -> str:
        stripped = value.strip()
        if len(stripped) < 10:
            raise ValueError("Request text must contain at least 10 non-whitespace characters.")
        if len(value) > 5000:
            raise ValueError("Request text must be at most 5000 characters.")
        return value


class ExtractedItem(BaseModel):
    """Schema requested from the Gemini model during structured extraction."""

    category: Category = Field(
        description="One of: deliverable, feature, constraint, date, responsibility."
    )
    label: ModelItemLabel = Field(
        description="Use 'Confirmed' only for concrete, unambiguous facts stated directly. Use 'Unclear' for vague or ambiguous statements."
    )
    text: str = Field(
        description="Short plain-language description of the point without adding assumptions."
    )
    quote: str = Field(
        description="Exact verbatim substring copied character-for-character from the pasted request."
    )
    checklist_keys: list[str] = Field(
        default_factory=list,
        description=(
            "Optional checklist keys directly addressed by this quote. Allowed values: "
            "deadline, budget, pages, features, content_provider, design_references, "
            "definition_of_done, hosting_domain, maintenance, approver."
        ),
    )


class ExtractionResult(BaseModel):
    """Top-level structured output returned by Gemini."""

    items: list[ExtractedItem] = Field(default_factory=list)


class ReviewItem(BaseModel):
    id: str
    category: Category
    label: ItemLabel
    text: str
    quote: str
    start: int | None = None
    end: int | None = None


class ReviewQuestion(BaseModel):
    id: str
    text: str
    options: list[str] = Field(default_factory=list)
    priority: int


class ReviewResponse(BaseModel):
    mode: ReviewMode
    items: list[ReviewItem]
    questions: list[ReviewQuestion]


class AuthCredentials(BaseModel):
    model_config = ConfigDict(extra="forbid")

    username: str = Field(..., min_length=2, max_length=64)
    password: str = Field(..., min_length=8, max_length=200)

    @field_validator("username")
    @classmethod
    def clean_username(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Username must be at least 2 characters.")
        return cleaned


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    username: str


class ProjectPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(..., min_length=1, max_length=200)
    request_text: str = Field(..., max_length=5000)
    data: dict[str, Any] = Field(default_factory=dict)

    @field_validator("title")
    @classmethod
    def clean_title(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Title cannot be blank.")
        return cleaned


class ProjectSummary(BaseModel):
    id: int
    title: str
    updated_at: datetime


class ProjectResponse(BaseModel):
    id: int
    title: str
    request_text: str
    data: dict[str, Any]
    updated_at: datetime
