from sqlalchemy import Engine, select
from sqlalchemy.orm import Session

from app.database import Base, SessionLocal, engine as default_engine
from app.models import ChecklistItem, VagueTerm

SEED_VAGUE_TERMS: list[dict[str, object]] = [
    {
        "term": "modern",
        "question": "By 'modern', do you have a specific visual style or reference sites in mind?",
        "options": [
            "Minimal and clean",
            "Bold and editorial",
            "Follow 2–3 reference sites I will share",
            "Other",
        ],
    },
    {
        "term": "simple",
        "question": "By 'simple', what scope do you mean?",
        "options": [
            "Single landing page",
            "2–5 static pages",
            "Small multi-page site with a contact form",
            "Other",
        ],
    },
    {
        "term": "quickly",
        "question": "By 'quickly', do you mean one week, one month or a specific date?",
        "options": ["One week", "One month", "A specific date", "Other"],
    },
    {
        "term": "ASAP",
        "question": "By 'ASAP', what is the exact target launch date?",
        "options": ["Within 3–5 days", "Within 2 weeks", "By a fixed calendar date", "Other"],
    },
    {
        "term": "soon",
        "question": "By 'soon', which delivery timeframe do you expect?",
        "options": ["Within 2 weeks", "Within 1 month", "Within this quarter", "Other"],
    },
    {
        "term": "clean",
        "question": "By 'clean', what layout and visual style should we target?",
        "options": [
            "Lots of whitespace and minimal colours",
            "Structured grid with clear sections",
            "Match our existing brand guidelines",
            "Other",
        ],
    },
    {
        "term": "professional",
        "question": "By 'professional', which tone or example site matches what you want?",
        "options": [
            "Corporate and formal",
            "Warm and approachable",
            "Match a competitor/reference site",
            "Other",
        ],
    },
    {
        "term": "user-friendly",
        "question": "By 'user-friendly', are there specific usability or accessibility requirements?",
        "options": [
            "Mobile-first layout",
            "WCAG AA accessibility compliance",
            "Simple navigation for non-technical users",
            "Other",
        ],
    },
    {
        "term": "fast",
        "question": "By 'fast', do you mean delivery speed or page-load performance?",
        "options": [
            "Quick turnaround / launch date",
            "Specific page speed score (e.g. Lighthouse 90+)",
            "Both",
            "Other",
        ],
    },
    {
        "term": "some",
        "question": "By 'some', how many items or sections do you need specifically?",
        "options": ["1–3 items", "4–8 items", "Exact list to be provided", "Other"],
    },
    {
        "term": "etc.",
        "question": "By 'etc.', what exact remaining items should be included in scope?",
        "options": [
            "Nothing beyond what is already listed",
            "I will send a complete list",
            "Standard essentials only (please propose)",
            "Other",
        ],
    },
]

# Lower priority number = higher impact on price and deadline.
SEED_CHECKLIST_ITEMS: list[dict[str, object]] = [
    {
        "key": "deadline",
        "label": "Deadline",
        "question": "What is the target delivery or launch date (including any key milestones)?",
        "priority": 1,
    },
    {
        "key": "budget",
        "label": "Budget",
        "question": "What is your budget range or pricing cap for this project?",
        "priority": 1,
    },
    {
        "key": "features",
        "label": "Features",
        "question": "Which exact features or interactive functions must be included in this version?",
        "priority": 1,
    },
    {
        "key": "pages",
        "label": "Pages",
        "question": "Which exact pages or screens need to be delivered?",
        "priority": 2,
    },
    {
        "key": "definition_of_done",
        "label": "Definition of done",
        "question": "What criteria must be met for you to consider the project complete and ready to launch?",
        "priority": 2,
    },
    {
        "key": "content_provider",
        "label": "Content provider",
        "question": "Who will provide the final copy, images, logo, and other assets — and by when?",
        "priority": 3,
    },
    {
        "key": "design_references",
        "label": "Design references",
        "question": "Are there brand guidelines or 2–3 reference sites whose style you want to follow?",
        "priority": 3,
    },
    {
        "key": "hosting_domain",
        "label": "Hosting/domain",
        "question": "Who will handle domain registration, hosting, and deployment?",
        "priority": 4,
    },
    {
        "key": "maintenance",
        "label": "Maintenance",
        "question": "Do you need ongoing maintenance, updates, or support after launch?",
        "priority": 5,
    },
    {
        "key": "approver",
        "label": "Approver",
        "question": "Who has final sign-off authority for designs, content, and launch?",
        "priority": 5,
    },
]


def seed_database(db: Session) -> None:
    """Insert missing reference rows without overwriting or duplicating existing ones."""
    existing_terms = set(db.scalars(select(VagueTerm.term)).all())
    for row in SEED_VAGUE_TERMS:
        if row["term"] not in existing_terms:
            db.add(VagueTerm(**row))

    existing_keys = set(db.scalars(select(ChecklistItem.key)).all())
    for row in SEED_CHECKLIST_ITEMS:
        if row["key"] not in existing_keys:
            db.add(ChecklistItem(**row))

    db.commit()


def init_db(target_engine: Engine | None = None) -> None:
    """Create tables if missing and idempotently seed reference data."""
    eng = target_engine if target_engine is not None else default_engine
    Base.metadata.create_all(bind=eng)
    if target_engine is None:
        with SessionLocal() as db:
            seed_database(db)
    else:
        with Session(bind=eng) as db:
            seed_database(db)
