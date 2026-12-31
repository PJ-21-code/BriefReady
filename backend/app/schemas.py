from typing import Literal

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
