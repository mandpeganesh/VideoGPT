"""Tests for authentication endpoints."""

import pytest


class TestAuthRegister:
    """Tests for POST /api/v1/auth/register"""

    def test_register_success(self, client):
        """Test successful user registration."""
        response = client.post(
            "/api/v1/auth/register",
            json={
                "email": "newuser@example.com",
                "password": "securepassword123",
                "full_name": "New User",
            },
        )
        assert response.status_code == 201
        data = response.json()
        assert data["email"] == "newuser@example.com"
        assert data["full_name"] == "New User"
        assert data["is_active"] is True
        assert "id" in data

    def test_register_duplicate_email(self, client, test_user):
        """Test registration with an already existing email."""
        response = client.post(
            "/api/v1/auth/register",
            json={
                "email": "test@example.com",
                "password": "anotherpassword123",
            },
        )
        assert response.status_code == 409
        assert "already exists" in response.json()["detail"]

    def test_register_short_password(self, client):
        """Test registration with a password that's too short."""
        response = client.post(
            "/api/v1/auth/register",
            json={
                "email": "newuser@example.com",
                "password": "short",
            },
        )
        assert response.status_code == 422

    def test_register_invalid_email(self, client):
        """Test registration with an invalid email format."""
        response = client.post(
            "/api/v1/auth/register",
            json={
                "email": "not-an-email",
                "password": "securepassword123",
            },
        )
        assert response.status_code == 422


class TestAuthLogin:
    """Tests for POST /api/v1/auth/login"""

    def test_login_success(self, client, test_user):
        """Test successful login."""
        response = client.post(
            "/api/v1/auth/login",
            json={
                "email": "test@example.com",
                "password": "testpassword123",
            },
        )
        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data
        assert "refresh_token" in data
        assert data["token_type"] == "bearer"

    def test_login_wrong_password(self, client, test_user):
        """Test login with incorrect password."""
        response = client.post(
            "/api/v1/auth/login",
            json={
                "email": "test@example.com",
                "password": "wrongpassword",
            },
        )
        assert response.status_code == 401

    def test_login_nonexistent_user(self, client):
        """Test login with an email that doesn't exist."""
        response = client.post(
            "/api/v1/auth/login",
            json={
                "email": "nobody@example.com",
                "password": "somepassword123",
            },
        )
        assert response.status_code == 401


class TestAuthMe:
    """Tests for GET /api/v1/auth/me"""

    def test_get_me_authenticated(self, client, auth_headers, test_user):
        """Test getting current user profile when authenticated."""
        response = client.get("/api/v1/auth/me", headers=auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert data["email"] == "test@example.com"
        assert data["full_name"] == "Test User"

    def test_get_me_unauthenticated(self, client):
        """Test getting current user profile without authentication."""
        response = client.get("/api/v1/auth/me")
        assert response.status_code == 403  # No auth header


class TestHealthEndpoints:
    """Tests for health check endpoints."""

    def test_root_serves_frontend(self, client):
        """Test root endpoint serves the frontend HTML page."""
        response = client.get("/")
        assert response.status_code == 200
        assert "text/html" in response.headers.get("content-type", "")

    def test_api_health(self, client):
        """Test API health check endpoint."""
        response = client.get("/api/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "running"
        assert "version" in data

    def test_health_check(self, client):
        """Test health check endpoint."""
        response = client.get("/health")
        assert response.status_code == 200
        assert response.json()["status"] == "healthy"
