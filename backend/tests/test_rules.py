from app.schemas import ExtractedItem
from app.seed import SEED_CHECKLIST_ITEMS, SEED_VAGUE_TERMS
from app.services.quote_checker import filter_verified_items, verify_quote
from app.services.rules import (
    ChecklistItemSpec,
    VagueTermSpec,
    apply_rules,
    find_vague_terms,
)

DEMO_TEXT = (
    "Build a modern website quickly for our bakery. "
    "We need a menu page and a contact form. I'll send the photos."
)

VAGUE_SPECS = [
    VagueTermSpec(
        term=str(r["term"]),
        question=str(r["question"]),
        options=tuple(r["options"]),  # type: ignore[arg-type]
    )
    for r in SEED_VAGUE_TERMS
]

CHECKLIST_SPECS = [
    ChecklistItemSpec(
        key=str(r["key"]),
        label=str(r["label"]),
        question=str(r["question"]),
        priority=int(r["priority"]),  # type: ignore[arg-type]
    )
    for r in SEED_CHECKLIST_ITEMS
]


def test_real_quote_accepted_with_exact_positions() -> None:
    match = verify_quote(DEMO_TEXT, "menu page")
    assert match is not None
    quote, start, end = match
    assert quote == "menu page"
    assert DEMO_TEXT[start:end] == "menu page"


def test_case_insensitive_quote_returns_original_casing() -> None:
    match = verify_quote(DEMO_TEXT, "MODERN WEBSITE")
    assert match is not None
    quote, start, end = match
    assert quote == "modern website"
    assert DEMO_TEXT[start:end] == "modern website"


def test_invented_or_empty_quote_rejected() -> None:
    assert verify_quote(DEMO_TEXT, "ecommerce checkout page") is None
    assert verify_quote(DEMO_TEXT, "") is None
    assert verify_quote(DEMO_TEXT, "   ") is None

    extracted = [
        ExtractedItem(
            category="deliverable",
            label="Confirmed",
            text="Online ordering checkout",
            quote="We need online checkout",
            checklist_keys=["features"],
        ),
        ExtractedItem(
            category="deliverable",
            label="Confirmed",
            text="Menu page",
            quote="menu page",
            checklist_keys=["pages"],
        ),
    ]
    verified = filter_verified_items(DEMO_TEXT, extracted)
    assert len(verified) == 1
    assert verified[0].quote == "menu page"


def test_vague_terms_match_whole_words_only() -> None:
    text = (
        "Someone wants the fastest cleaner breakfast site. "
        "Please modernize it sooner, etcetera is not a match."
    )
    matches = find_vague_terms(text, VAGUE_SPECS)
    assert matches == []

    real_text = "We need a FAST, User-Friendly site ASAP with some pages, etc."
    found_terms = {m.spec.term.lower() for m in find_vague_terms(real_text, VAGUE_SPECS)}
    assert found_terms == {"fast", "user-friendly", "asap", "some", "etc."}


def test_quickly_leaves_deadline_missing_and_downgrades_confirmed() -> None:
    extracted = [
        ExtractedItem(
            category="date",
            label="Confirmed",
            text="Quick delivery",
            quote="quickly",
            checklist_keys=["deadline"],
        ),
        ExtractedItem(
            category="deliverable",
            label="Confirmed",
            text="Menu page",
            quote="menu page",
            checklist_keys=["pages"],
        ),
        ExtractedItem(
            category="feature",
            label="Confirmed",
            text="Contact form",
            quote="contact form",
            checklist_keys=["features"],
        ),
        ExtractedItem(
            category="responsibility",
            label="Confirmed",
            text="Client sends photos",
            quote="I'll send the photos.",
            checklist_keys=["content_provider"],
        ),
    ]
    result = apply_rules(DEMO_TEXT, extracted, VAGUE_SPECS, CHECKLIST_SPECS, mode="ai")

    # No Confirmed item should ever have a vague quote like "quickly".
    quickly_items = [i for i in result.items if i.quote.lower() == "quickly"]
    assert len(quickly_items) == 1
    assert quickly_items[0].label == "Unclear"
    assert quickly_items[0].start is not None and quickly_items[0].end is not None
    assert DEMO_TEXT[quickly_items[0].start : quickly_items[0].end] == "quickly"

    # Deadline MUST still be Missing.
    missing_texts = [i.text for i in result.items if i.label == "Missing"]
    assert "Deadline: To be confirmed" in missing_texts
    assert "Pages: To be confirmed" not in missing_texts
    assert "Features: To be confirmed" not in missing_texts
    assert "Content provider: To be confirmed" not in missing_texts

    # Vague term questions must always include "Other".
    quickly_questions = [q for q in result.questions if "quickly" in q.text.lower()]
    assert len(quickly_questions) == 1
    assert "Other" in quickly_questions[0].options
    assert quickly_questions[0].priority == 1


def test_concrete_date_covers_deadline() -> None:
    text = "Launch the bakery site by 15 May 2027 with a menu page."
    extracted = [
        ExtractedItem(
            category="date",
            label="Confirmed",
            text="Launch date is 15 May 2027",
            quote="by 15 May 2027",
            checklist_keys=["deadline"],
        ),
    ]
    result = apply_rules(text, extracted, VAGUE_SPECS, CHECKLIST_SPECS, mode="ai")
    missing_texts = [i.text for i in result.items if i.label == "Missing"]
    assert "Deadline: To be confirmed" not in missing_texts


def test_questions_ordered_by_priority() -> None:
    result = apply_rules(DEMO_TEXT, [], VAGUE_SPECS, CHECKLIST_SPECS, mode="rules")
    priorities = [q.priority for q in result.questions]
    assert priorities == sorted(priorities)
    assert result.mode == "rules"
    # In rules-only mode, nothing should be Confirmed.
    assert all(i.label != "Confirmed" for i in result.items)
