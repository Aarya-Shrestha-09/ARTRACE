"""
Tests for authentication endpoints.
"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import User
from app.utils.security import decrypt_data


@pytest.fixture
def user_payload():
    return {
        "username": "testuser",
        "password": "Password123",
        "email": "testuser@example.com",
        "phone": "+1234567890",
    }


def test_register_user(client: TestClient, test_db, user_payload: dict):
    response = client.post("/api/auth/register", json=user_payload)
    assert response.status_code == 201
    data = response.json()
    assert data["username"] == user_payload["username"]
    assert data["email"] == user_payload["email"]
    assert data["phone"] == user_payload["phone"]
    assert "id" in data

    # Verify in DB that it is encrypted
    with Session(test_db) as session:
        result = session.execute(select(User).where(User.username == user_payload["username"]))
        user = result.scalar_one_or_none()
    assert user is not None
    assert user.encrypted_email != user_payload["email"]
    assert decrypt_data(user.encrypted_email) == user_payload["email"]
    assert user.encrypted_phone != user_payload["phone"]
    assert decrypt_data(user.encrypted_phone) == user_payload["phone"]


def test_register_duplicate_username(client: TestClient, user_payload: dict):
    # First registration
    response = client.post("/api/auth/register", json=user_payload)
    assert response.status_code == 201

    # Second registration with same username
    response = client.post("/api/auth/register", json=user_payload)
    assert response.status_code == 400
    assert "already registered" in response.json()["detail"]


def test_register_invalid_password(client: TestClient):
    payload = {
        "username": "testuser",
        "password": "password",  # Missing number
        "email": "testuser@example.com",
    }
    response = client.post("/api/auth/register", json=payload)
    assert response.status_code == 422


def test_login_success(client: TestClient, user_payload: dict):
    # Register first
    client.post("/api/auth/register", json=user_payload)

    # Login
    response = client.post(
        "/api/auth/login",
        data={"username": user_payload["username"], "password": user_payload["password"]}
    )
    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"


def test_login_invalid_credentials(client: TestClient, user_payload: dict):
    # Register first
    client.post("/api/auth/register", json=user_payload)

    # Login with wrong password
    response = client.post(
        "/api/auth/login",
        data={"username": user_payload["username"], "password": "WrongPassword123"}
    )
    assert response.status_code == 401


def test_read_users_me(client: TestClient, user_payload: dict):
    # Register
    client.post("/api/auth/register", json=user_payload)

    # Login
    login_response = client.post(
        "/api/auth/login",
        data={"username": user_payload["username"], "password": user_payload["password"]}
    )
    token = login_response.json()["access_token"]

    # Get profile
    response = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {token}"}
    )
    assert response.status_code == 200
    data = response.json()
    assert data["username"] == user_payload["username"]
    assert data["email"] == user_payload["email"]
    assert data["phone"] == user_payload["phone"]

def test_read_users_me_unauthorized(client: TestClient):
    response = client.get("/api/auth/me")
    assert response.status_code == 401
