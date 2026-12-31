from dataclasses import dataclass

from app.schemas import Category, ExtractedItem, ModelItemLabel


@dataclass(frozen=True)
class VerifiedItem:
    category: Category
    label: ModelItemLabel
    text: str
    quote: str
    start: int
    end: int
    checklist_keys: tuple[str, ...]


def verify_quote(source_text: str, quote: str) -> tuple[str, int, int] | None:
    """Return (exact_slice, start, end) if quote exists verbatim in source_text, else None.

    Checks case-sensitively first, then trims surrounding whitespace, then falls back
    to case-insensitive matching while returning the original casing slice from source_text.
    """
    if not source_text or not quote or not quote.strip():
        return None

    idx = source_text.find(quote)
    if idx != -1:
        return source_text[idx : idx + len(quote)], idx, idx + len(quote)

    cleaned = quote.strip()
    idx = source_text.find(cleaned)
    if idx != -1:
        return source_text[idx : idx + len(cleaned)], idx, idx + len(cleaned)

    idx = source_text.lower().find(cleaned.lower())
    if idx != -1:
        return source_text[idx : idx + len(cleaned)], idx, idx + len(cleaned)

    return None


def filter_verified_items(
    source_text: str,
    extracted_items: list[ExtractedItem],
) -> list[VerifiedItem]:
    """Keep only extracted items whose quote appears word-for-word in source_text."""
    verified: list[VerifiedItem] = []
    for item in extracted_items:
        match = verify_quote(source_text, item.quote)
        if match is None:
            # Rule 2: No quote, no Confirmed (and no fabricated Unclear quotes either).
            continue
        exact_quote, start, end = match
        text = item.text.strip()
        if not text:
            continue
        verified.append(
            VerifiedItem(
                category=item.category,
                label=item.label,
                text=text,
                quote=exact_quote,
                start=start,
                end=end,
                checklist_keys=tuple(item.checklist_keys),
            )
        )
    return verified
