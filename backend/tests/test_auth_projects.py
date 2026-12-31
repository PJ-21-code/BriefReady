from collections.abc import Generator
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
import pytest
from sqlalchemy.orm import Session, sessionmaker

from app.config import Settings
from app.database import build_engine, get_db
from app.main import app, limiter
from app.seed import init_db


@pytest.fixture()
def client(tmp_path: Path) -> Generator[TestClient, None, None]:
    db_file = tmp_path / "test_auth.db"
    eng = build_engine(f"sqlite:///{db_file}")
    init_db(eng)
    testing_session = sessionmaker(bind=eng, autoflush=False, autocommit=False, expire_on_commit=False)

    def override_get_db() -> Generator[Session, None, None]:
        db = testing_session()
        try:
            yield db
        finally:
            db.close()

    test_settings = Settings(secret_key="test-secret-key-for-pytest-only-32bytes", jwt_expire_minutes=60)
    limiter.reset()
    app.dependency_overrides[get_db] = override_get_db
    with patch("app.services.auth.get_settings", return_value=test_settings):
        with TestClient(app) as tc:
            yield tc
    app.dependency_overrides.clear()
    limiter.reset()
    eng.dispose()


def _register_and_header(client: TestClient, username: str, password: str = "longpass123") -> dict[str, str]:
    resp = client.post("/api/auth/register", json={"username": username, "password": password})
    assert resp.status_code == 201
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_register_login_and_case_insensitive_username(client: TestClient) -> None:
    # Short password rejected.
    bad = client.post("/api/auth/register", json={"username": "alice", "password": "short"})
    assert bad.status_code == 422

    reg = client.post("/api/auth/register", json={"username": "Alice", "password": "longpass123"})
    assert reg.status_code == 201
    assert reg.json()["username"] == "Alice"
    assert reg.json()["access_token"]

    # Duplicate ignoring case rejected.
    dup = client.post("/api/auth/register", json={"username": "alice", "password": "longpass123"})
    assert dup.status_code == 409

    # Login works ignoring case; wrong password rejected.
    ok_login = client.post("/api/auth/login", json={"username": "ALICE", "password": "longpass123"})
    assert ok_login.status_code == 200
    assert ok_login.json()["access_token"]

    bad_login = client.post("/api/auth/login", json={"username": "alice", "password": "wrongpassword"})
    assert bad_login.status_code == 401


def test_user_b_cannot_read_change_or_delete_user_a_project(client: TestClient) -> None:
    headers_a = _register_and_header(client, "usera")
    headers_b = _register_and_header(client, "userb")

    create = client.post(
        "/api/projects",
        headers=headers_a,
        json={
            "title": "Bakery site",
            "request_text": "Build a website for our bakery with a menu page.",
            "data": {"mode": "rules", "items": [], "brief": "", "checklist": [], "questions": []},
        },
    )
    assert create.status_code == 201
    project_id = create.json()["id"]

    # User A can list and read.
    assert len(client.get("/api/projects", headers=headers_a).json()) == 1
    assert client.get(f"/api/projects/{project_id}", headers=headers_a).status_code == 200

    # User B sees empty list and gets 404 on read, update, delete.
    assert client.get("/api/projects", headers=headers_b).json() == []
    assert client.get(f"/api/projects/{project_id}", headers=headers_b).status_code == 404
    assert (
        client.put(
            f"/api/projects/{project_id}",
            headers=headers_b,
            json={"title": "Hacked", "request_text": "Tampered", "data": {}},
        ).status_code
        == 404
    )
    assert client.delete(f"/api/projects/{project_id}", headers=headers_b).status_code == 404

    # User A's project is unchanged and can be updated/deleted by A.
    upd = client.put(
        f"/api/projects/{project_id}",
        headers=headers_a,
        json={
            "title": "Bakery site v2",
            "request_text": "Updated request text.",
            "data": {"mode": "ai", "items": [], "brief": "b", "checklist": [], "questions": []},
        },
    )
    assert upd.status_code == 200
    assert upd.json()["title"] == "Bakery site v2"
    assert client.delete(f"/api/projects/{project_id}", headers=headers_a).status_code == 204
    assert client.get("/api/projects", headers=headers_a).json() == []


def test_projects_require_auth(client: TestClient) -> None:
    assert client.get("/api/projects").status_code == 401
