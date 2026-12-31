from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import datetime, timezone
import logging

from fastapi import Depends, FastAPI, HTTPException, Request, Response, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models import ChecklistItem, Project, ReviewStat, User, VagueTerm
from app.schemas import (
    AuthCredentials,
    AuthResponse,
    ProjectPayload,
    ProjectResponse,
    ProjectSummary,
    ReviewRequest,
    ReviewResponse,
)
from app.seed import init_db
from app.services.auth import (
    create_access_token,
    get_current_user,
    hash_password,
    verify_password,
)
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
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"],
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


@app.post("/api/auth/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit("10/minute")
def register(
    request: Request,
    payload: AuthCredentials,
    db: Session = Depends(get_db),
) -> AuthResponse:
    _ = request
    username_lower = payload.username.lower()
    existing = db.scalar(select(User.id).where(User.username_lower == username_lower))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="That username is already taken.",
        )

    user = User(
        username=payload.username,
        username_lower=username_lower,
        password_hash=hash_password(payload.password),
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="That username is already taken.",
        )
    db.refresh(user)
    token = create_access_token(user.id, user.username)
    logger.info("User registered user_id=%d", user.id)
    return AuthResponse(access_token=token, username=user.username)


@app.post("/api/auth/login", response_model=AuthResponse)
@limiter.limit("10/minute")
def login(
    request: Request,
    payload: AuthCredentials,
    db: Session = Depends(get_db),
) -> AuthResponse:
    _ = request
    user = db.scalar(select(User).where(User.username_lower == payload.username.lower()))
    if user is None or not verify_password(user.password_hash, payload.password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password.",
        )
    token = create_access_token(user.id, user.username)
    logger.info("User logged in user_id=%d", user.id)
    return AuthResponse(access_token=token, username=user.username)


@app.get("/api/projects", response_model=list[ProjectSummary])
def list_projects(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ProjectSummary]:
    rows = db.scalars(
        select(Project)
        .where(Project.user_id == current_user.id)
        .order_by(Project.updated_at.desc(), Project.id.desc())
    ).all()
    return [
        ProjectSummary(id=row.id, title=row.title, updated_at=row.updated_at)
        for row in rows
    ]


@app.post("/api/projects", response_model=ProjectResponse, status_code=status.HTTP_201_CREATED)
def create_project(
    payload: ProjectPayload,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProjectResponse:
    now = datetime.now(timezone.utc)
    project = Project(
        user_id=current_user.id,
        title=payload.title,
        request_text=payload.request_text,
        data=payload.data,
        updated_at=now,
    )
    db.add(project)
    db.commit()
    db.refresh(project)
    return ProjectResponse(
        id=project.id,
        title=project.title,
        request_text=project.request_text,
        data=project.data,
        updated_at=project.updated_at,
    )


@app.get("/api/projects/{project_id}", response_model=ProjectResponse)
def get_project(
    project_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProjectResponse:
    project = db.scalar(
        select(Project).where(Project.id == project_id, Project.user_id == current_user.id)
    )
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found.")
    return ProjectResponse(
        id=project.id,
        title=project.title,
        request_text=project.request_text,
        data=project.data,
        updated_at=project.updated_at,
    )


@app.put("/api/projects/{project_id}", response_model=ProjectResponse)
def update_project(
    project_id: int,
    payload: ProjectPayload,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProjectResponse:
    project = db.scalar(
        select(Project).where(Project.id == project_id, Project.user_id == current_user.id)
    )
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found.")
    project.title = payload.title
    project.request_text = payload.request_text
    project.data = payload.data
    project.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(project)
    return ProjectResponse(
        id=project.id,
        title=project.title,
        request_text=project.request_text,
        data=project.data,
        updated_at=project.updated_at,
    )


@app.delete("/api/projects/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(
    project_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    project = db.scalar(
        select(Project).where(Project.id == project_id, Project.user_id == current_user.id)
    )
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found.")
    db.delete(project)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
