from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
import logging

from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models import ChecklistItem, ReviewStat, VagueTerm
from app.schemas import ReviewRequest, ReviewResponse
from app.seed import init_db
from app.services.extractor import extract_items
from app.services.rules import ChecklistItemSpec, VagueTermSpec, apply_rules

logger = logging.getLogger(__name__)
settings = get_settings()

# Rate limiting keeps IP addresses in memory only; never persisted to the database.
limiter = Limiter(key_func=get_remote_address)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    init_db()
    yield


app = FastAPI(title="BriefReady API", version="0.2.0", lifespan=lifespan)
app.state.limiter = limiter

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type"],
)


@app.exception_handler(RateLimitExceeded)
async def rate_limit_handler(_request: Request, _exc: RateLimitExceeded) -> JSONResponse:
    return JSONResponse(
        status_code=429,
        content={"detail": "Too many review requests. Please wait a minute and try again."},
    )


@app.exception_handler(RequestValidationError)
async def validation_error_handler(_request: Request, exc: RequestValidationError) -> JSONResponse:
    # Strip Pydantic's "input" field so pasted request text is never echoed in errors.
    messages: list[str] = []
    for err in exc.errors():
        loc = ".".join(str(part) for part in err.get("loc", []) if part != "body")
        msg = err.get("msg", "Invalid input.")
        messages.append(f"{loc}: {msg}" if loc else msg)
    detail = "; ".join(messages) or "Invalid request payload."
    return JSONResponse(status_code=422, content={"detail": detail})


@app.exception_handler(Exception)
async def unexpected_error_handler(_request: Request, exc: Exception) -> JSONResponse:
    logger.error("Unhandled server error (%s).", type(exc).__name__)
    return JSONResponse(
        status_code=500,
        content={"detail": "An unexpected error occurred while processing your request."},
    )


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/api/review", response_model=ReviewResponse)
@limiter.limit("20/minute")
def review_request(
    request: Request,
    payload: ReviewRequest,
    db: Session = Depends(get_db),
) -> ReviewResponse:
    _ = request  # Required by slowapi limiter decorator.
    current_settings = get_settings()

    vague_rows = db.scalars(select(VagueTerm)).all()
    checklist_rows = db.scalars(select(ChecklistItem)).all()

    vague_specs = [
        VagueTermSpec(term=row.term, question=row.question, options=tuple(row.options))
        for row in vague_rows
    ]
    checklist_specs = [
        ChecklistItemSpec(
            key=row.key,
            label=row.label,
            question=row.question,
            priority=row.priority,
        )
        for row in checklist_rows
    ]

    outcome = extract_items(
        request_text=payload.text,
        api_key=current_settings.gemini_api_key,
        model=current_settings.gemini_model,
    )

    result = apply_rules(
        source_text=payload.text,
        extracted_items=outcome.items,
        vague_terms=vague_specs,
        checklist_items=checklist_specs,
        mode=outcome.mode,
    )

    confirmed_count = sum(1 for item in result.items if item.label == "Confirmed")
    unclear_count = sum(1 for item in result.items if item.label == "Unclear")
    missing_count = sum(1 for item in result.items if item.label == "Missing")

    db.add(
        ReviewStat(
            confirmed_count=confirmed_count,
            unclear_count=unclear_count,
            missing_count=missing_count,
            mode=result.mode,
        )
    )
    db.commit()

    logger.info(
        "Review completed mode=%s confirmed=%d unclear=%d missing=%d",
        result.mode,
        confirmed_count,
        unclear_count,
        missing_count,
    )
    return result
