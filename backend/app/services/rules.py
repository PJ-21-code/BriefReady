from collections.abc import Sequence
from dataclasses import dataclass
import re

from app.schemas import Category, ExtractedItem, ReviewItem, ReviewMode, ReviewQuestion, ReviewResponse
from app.services.quote_checker import VerifiedItem, filter_verified_items


@dataclass(frozen=True)
class VagueTermSpec:
    term: str
    question: str
    options: tuple[str, ...]


@dataclass(frozen=True)
class ChecklistItemSpec:
    key: str
    label: str
    question: str
    priority: int


@dataclass(frozen=True)
class VagueMatch:
    spec: VagueTermSpec
    quote: str
    start: int
    end: int


VAGUE_DEADLINE_TERMS = frozenset({"quickly", "asap", "soon", "fast"})

VAGUE_TERM_PRIORITY: dict[str, int] = {
    "quickly": 1,
    "asap": 1,
    "soon": 1,
    "some": 2,
    "etc.": 2,
    "simple": 2,
    "fast": 2,
    "modern": 3,
    "clean": 3,
    "professional": 3,
    "user-friendly": 3,
}

VAGUE_TERM_CATEGORY: dict[str, Category] = {
    "quickly": "date",
    "asap": "date",
    "soon": "date",
    "fast": "constraint",
    "some": "deliverable",
    "etc.": "deliverable",
    "simple": "constraint",
    "modern": "constraint",
    "clean": "constraint",
    "professional": "constraint",
    "user-friendly": "constraint",
}

CHECKLIST_CATEGORY: dict[str, Category] = {
    "deadline": "date",
    "budget": "constraint",
    "pages": "deliverable",
    "features": "feature",
    "content_provider": "responsibility",
    "design_references": "constraint",
    "definition_of_done": "constraint",
    "hosting_domain": "responsibility",
    "maintenance": "responsibility",
    "approver": "responsibility",
}

_CONCRETE_DATE_PATTERN = re.compile(
    r"(\d|"
    r"\b(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|"
    r"jul(?:y)?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\b|"
    r"\b(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b|"
    r"\b(?:tomorrow|tonight|next\s+(?:week|month|quarter|year)|"
    r"end\s+of\s+(?:the\s+)?(?:week|month|quarter|year))\b)",
    re.IGNORECASE,
)

_DEADLINE_KEY_ALIASES: dict[str, str] = {
    "content provider": "content_provider",
    "design references": "design_references",
    "definition of done": "definition_of_done",
    "hosting/domain": "hosting_domain",
    "hosting domain": "hosting_domain",
}


def normalize_checklist_key(raw_key: str) -> str:
    cleaned = raw_key.strip().lower()
    if cleaned in _DEADLINE_KEY_ALIASES:
        return _DEADLINE_KEY_ALIASES[cleaned]
    return re.sub(r"[\s/]+", "_", cleaned)


def _compile_whole_word_pattern(term: str) -> re.Pattern[str]:
    return re.compile(rf"(?<!\w){re.escape(term)}(?!\w)", re.IGNORECASE)


def find_vague_terms(source_text: str, vague_terms: Sequence[VagueTermSpec]) -> list[VagueMatch]:
    """Return the first whole-word, case-insensitive match for each vague term found."""
    matches: list[VagueMatch] = []
    seen_terms: set[str] = set()

    for spec in vague_terms:
        key = spec.term.lower()
        if key in seen_terms:
            continue
        pattern = _compile_whole_word_pattern(spec.term)
        found = pattern.search(source_text)
        if found:
            seen_terms.add(key)
            matches.append(
                VagueMatch(
                    spec=spec,
                    quote=source_text[found.start() : found.end()],
                    start=found.start(),
                    end=found.end(),
                )
            )
    return matches


def _has_concrete_deadline(quote: str) -> bool:
    return bool(_CONCRETE_DATE_PATTERN.search(quote))


def _contains_vague_deadline_term(text: str) -> bool:
    for term in VAGUE_DEADLINE_TERMS:
        if _compile_whole_word_pattern(term).search(text):
            return True
    return False


def _is_entirely_vague_term(quote: str, vague_terms: Sequence[VagueTermSpec]) -> bool:
    stripped = quote.strip().strip(".,;:!?\"'()").lower()
    return any(stripped == spec.term.lower() for spec in vague_terms)


def _ensure_other_option(options: Sequence[str]) -> list[str]:
    result = [opt for opt in options if opt.strip()]
    if not any(opt.strip().lower() == "other" for opt in result):
        result.append("Other")
    return result


def _reconcile_label_and_keys(
    item: VerifiedItem,
    vague_terms: Sequence[VagueTermSpec],
    valid_checklist_keys: set[str],
) -> tuple[str, set[str]]:
    """Enforce rule checks: vague quotes cannot be Confirmed and never cover deadline."""
    label = item.label
    normalized_keys = {
        norm
        for raw in item.checklist_keys
        if (norm := normalize_checklist_key(raw)) in valid_checklist_keys
    }

    if _is_entirely_vague_term(item.quote, vague_terms):
        label = "Unclear"

    if label == "Confirmed" and ("deadline" in normalized_keys or item.category == "date"):
        if _contains_vague_deadline_term(item.quote) and not _has_concrete_deadline(item.quote):
            label = "Unclear"
            normalized_keys.discard("deadline")

    if label == "Confirmed" and "deadline" in normalized_keys and not _has_concrete_deadline(item.quote):
        # Do not let vague phrases like "as soon as possible" satisfy deadline.
        normalized_keys.discard("deadline")
        label = "Unclear"

    if label != "Confirmed":
        return label, set()

    if item.category == "date" and _has_concrete_deadline(item.quote) and "deadline" in valid_checklist_keys:
        normalized_keys.add("deadline")

    return label, normalized_keys


def apply_rules(
    source_text: str,
    extracted_items: list[ExtractedItem],
    vague_terms: Sequence[VagueTermSpec],
    checklist_items: Sequence[ChecklistItemSpec],
    mode: ReviewMode,
) -> ReviewResponse:
    """Run quote checking, vague-term matching, missing-item checklist, and question ranking."""
    verified_items = filter_verified_items(source_text, extracted_items)
    valid_checklist_keys = {ci.key for ci in checklist_items}

    review_items: list[ReviewItem] = []
    covered_keys: set[str] = set()
    existing_unclear_quotes: set[str] = set()

    for idx, verified in enumerate(verified_items, start=1):
        label, item_keys = _reconcile_label_and_keys(verified, vague_terms, valid_checklist_keys)
        if label == "Confirmed":
            covered_keys.update(item_keys)
        else:
            existing_unclear_quotes.add(verified.quote.strip().lower())

        review_items.append(
            ReviewItem(
                id=f"item-{idx}",
                category=verified.category,
                label=label,  # type: ignore[arg-type]
                text=verified.text,
                quote=verified.quote,
                start=verified.start,
                end=verified.end,
            )
        )

    vague_matches = find_vague_terms(source_text, vague_terms)
    ranked_questions: list[tuple[int, int, str, list[str]]] = []
    order_seq = 0

    for match in vague_matches:
        term_lower = match.spec.term.lower()
        if term_lower not in existing_unclear_quotes:
            review_items.append(
                ReviewItem(
                    id=f"item-{len(review_items) + 1}",
                    category=VAGUE_TERM_CATEGORY.get(term_lower, "constraint"),
                    label="Unclear",
                    text=f"Vague term '{match.quote}' needs clarification.",
                    quote=match.quote,
                    start=match.start,
                    end=match.end,
                )
            )
            existing_unclear_quotes.add(term_lower)

        order_seq += 1
        priority = VAGUE_TERM_PRIORITY.get(term_lower, 3)
        ranked_questions.append(
            (priority, order_seq, match.spec.question, _ensure_other_option(match.spec.options))
        )

    sorted_checklist = sorted(checklist_items, key=lambda c: (c.priority, c.key))
    for ci in sorted_checklist:
        if ci.key in covered_keys:
            continue
        review_items.append(
            ReviewItem(
                id=f"item-{len(review_items) + 1}",
                category=CHECKLIST_CATEGORY.get(ci.key, "constraint"),
                label="Missing",
                text=f"{ci.label}: To be confirmed",
                quote="",
                start=None,
                end=None,
            )
        )
        order_seq += 1
        ranked_questions.append((ci.priority, order_seq, ci.question, []))

    ranked_questions.sort(key=lambda entry: (entry[0], entry[1]))
    questions = [
        ReviewQuestion(id=f"q-{idx}", text=q_text, options=q_opts, priority=priority)
        for idx, (priority, _seq, q_text, q_opts) in enumerate(ranked_questions, start=1)
    ]

    return ReviewResponse(mode=mode, items=review_items, questions=questions)
