def _auth_header(client, email: str) -> dict[str, str]:
    registered = client.post("/auth/register", json={"email": email, "password": "password123"})
    assert registered.status_code == 201
    token = client.post("/auth/login", data={"username": email, "password": "password123"})
    assert token.status_code == 200
    return {"Authorization": f"Bearer {token.json()['access_token']}"}


def test_home_page_is_the_browser_app(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "Study Guide" in response.text
    assert "/static/app.js" in response.text


def test_register_rejects_a_short_password(client):
    response = client.post("/auth/register", json={"email": "short@example.com", "password": "short"})
    assert response.status_code == 422


def test_duplicate_email_is_rejected(client):
    first = client.post("/auth/register", json={"email": "ada@example.com", "password": "password123"})
    second = client.post("/auth/register", json={"email": "ada@example.com", "password": "password123"})
    assert first.status_code == 201
    assert second.status_code == 409


def test_users_only_see_their_own_notes(client):
    ada = _auth_header(client, "ada@example.com")
    grace = _auth_header(client, "grace@example.com")

    uploaded = client.post(
        "/documents",
        headers=ada,
        files={"file": ("notes.md", b"# Git branching\n\nUse git switch.\n", "text/markdown")},
    )
    assert uploaded.status_code == 201
    document_id = uploaded.json()["id"]

    assert client.get("/documents", headers=grace).json() == []
    assert client.get(f"/documents/{document_id}", headers=grace).status_code == 404
    assert client.get("/documents", headers=ada).json()[0]["id"] == document_id

    stolen_job = client.post(
        "/jobs",
        headers=grace,
        json={"document_id": document_id, "topic": "git branching", "audience": "beginner"},
    )
    assert stolen_job.status_code == 404


def test_job_runner_can_open_the_database_after_startup(client):
    from app.services.runner import _session_factory

    factory = _session_factory()
    assert factory is not None
    db = factory()
    db.close()


def test_notes_upload_requires_login(client):
    response = client.post(
        "/documents",
        files={"file": ("notes.md", b"# Notes\n", "text/markdown")},
    )
    assert response.status_code == 401
