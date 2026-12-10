"""Accounts and the private vault: only the owner can ever reach a saved piece."""

import os

import pytest

ADMIN = {"X-Admin-Key": "test-admin-key"}
FORM = {"declaredOrigin": "human", "medium": "oil"}


def _signup(client, email):
    r = client.post("/api/auth/register", json={"email": email, "password": "correct horse 1"})
    assert r.status_code == 201, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def _analyze(client, test_image_file):
    r = client.post("/api/analyze", files={"image": test_image_file}, data=FORM)
    assert r.status_code == 200
    return r.json()["reportId"], {"X-Owner-Token": r.json()["ownerToken"]}


@pytest.fixture
def saved(client, test_image_file):
    """Alice analyses a piece and saves it to her vault."""
    alice = _signup(client, "Alice@Example.com")
    rid, owner = _analyze(client, test_image_file)
    r = client.post(f"/api/vault/{rid}", headers={**alice, **owner})
    assert r.status_code == 200, r.text
    return rid, alice, owner, r.json()


def test_register_login_logout(client):
    _signup(client, "bob@example.com")
    creds = {"email": " BOB@example.com ", "password": "correct horse 1"}
    r = client.post("/api/auth/login", json=creds)
    assert r.status_code == 200
    h = {"Authorization": f"Bearer {r.json()['token']}"}
    assert client.get("/api/auth/me", headers=h).json() == {"email": "bob@example.com"}
    assert client.post("/api/auth/logout", headers=h).status_code == 200
    assert client.get("/api/auth/me", headers=h).status_code == 401


def test_login_errors_do_not_reveal_which_part_was_wrong(client):
    _signup(client, "bob@example.com")
    wrong_pw = client.post("/api/auth/login", json={"email": "bob@example.com", "password": "x" * 12})
    no_user = client.post("/api/auth/login", json={"email": "nobody@example.com", "password": "x" * 12})
    assert wrong_pw.status_code == no_user.status_code == 401
    assert wrong_pw.json() == no_user.json()


def test_password_is_hashed_and_short_passwords_rejected(client, test_db):
    _signup(client, "bob@example.com")
    with test_db.connect() as c:
        stored = c.exec_driver_sql("SELECT password_hash FROM users").scalar()
    assert stored.startswith("scrypt$") and "correct horse" not in stored
    r = client.post("/api/auth/register", json={"email": "c@example.com", "password": "short"})
    assert r.status_code == 422


def test_saved_piece_is_listed_and_private(client, saved):
    rid, alice, owner, body = saved
    assert body["imageUrl"] == f"/api/vault/{rid}/image"
    assert [p["reportId"] for p in client.get("/api/vault", headers=alice).json()] == [rid]
    assert client.get(f"/api/vault/{rid}", headers=alice).status_code == 200
    img = client.get(f"/api/vault/{rid}/image", headers=alice)
    assert img.status_code == 200 and img.headers["cache-control"] == "private, no-store"

    # Image left the public folder
    from app.config import settings
    assert os.listdir(settings.upload_dir) == []


def test_nobody_else_can_reach_a_saved_piece(client, saved):
    rid, alice, owner, _ = saved
    eve = _signup(client, "eve@example.com")
    for url in (f"/api/vault/{rid}", f"/api/vault/{rid}/image"):
        assert client.get(url, headers=eve).status_code == 404
        assert client.get(url).status_code == 401
    assert client.get("/api/vault", headers=eve).json() == []
    # Same 404 as an ID that doesn't exist
    assert client.get(f"/api/vault/{rid}", headers=eve).json()["detail"] == f"Report '{rid}' not found."
    # Old one-time token and the admin key no longer open it, and admin listing hides it
    assert client.get(f"/api/reports/{rid}", headers=owner).status_code == 404
    assert client.get(f"/api/reports/{rid}", headers=ADMIN).status_code == 404
    assert client.delete(f"/api/reports/{rid}", headers=ADMIN).status_code == 404
    assert client.get("/api/reports", headers=ADMIN).json() == []
    # Eve can't claim it either, even with the old token
    assert client.post(f"/api/vault/{rid}", headers={**eve, **owner}).status_code == 404


def test_saving_needs_the_owner_token(client, test_image_file):
    alice = _signup(client, "alice@example.com")
    rid, owner = _analyze(client, test_image_file)
    assert client.post(f"/api/vault/{rid}", headers=alice).status_code == 404
    bad = {"X-Owner-Token": "nope"}
    assert client.post(f"/api/vault/{rid}", headers={**alice, **bad}).status_code == 404
    assert client.post(f"/api/vault/{rid}", headers={**alice, **ADMIN}).status_code == 404
    assert client.post(f"/api/vault/{rid}", headers=owner).status_code == 401
    # Saving twice is harmless
    assert client.post(f"/api/vault/{rid}", headers={**alice, **owner}).status_code == 200
    assert client.post(f"/api/vault/{rid}", headers=alice).status_code == 200


def test_owner_can_delete_and_restore_without_losing_the_image(client, saved):
    rid, alice, _, _ = saved
    assert client.delete(f"/api/reports/{rid}", headers=alice).status_code == 200
    assert client.get("/api/vault", headers=alice).json() == []
    assert client.post(f"/api/reports/{rid}/restore", headers=alice).status_code == 200
    assert client.get(f"/api/vault/{rid}/image", headers=alice).status_code == 200


def test_bad_session_token_is_rejected(client):
    assert client.get("/api/vault", headers={"Authorization": "Bearer junk"}).status_code == 401
