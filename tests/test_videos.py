"""Tests for video endpoints."""

import pytest
from unittest.mock import patch, MagicMock


class TestVideoSubmit:
    """Tests for POST /api/v1/videos/"""

    @patch("app.routers.videos.threading")
    def test_submit_youtube_video(self, mock_threading, client, auth_headers):
        """Test submitting a YouTube video URL."""
        mock_thread = MagicMock()
        mock_threading.Thread.return_value = mock_thread

        response = client.post(
            "/api/v1/videos/",
            json={
                "url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
                "title": "Test Video",
            },
            headers=auth_headers,
        )
        assert response.status_code == 201
        data = response.json()
        assert data["url"] == "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
        assert data["video_type"] == "youtube"
        assert data["status"] == "pending"
        mock_threading.Thread.assert_called_once()
        mock_thread.start.assert_called_once()

    @patch("app.routers.videos.threading")
    def test_submit_mp4_video(self, mock_threading, client, auth_headers):
        """Test submitting an MP4 video URL."""
        mock_thread = MagicMock()
        mock_threading.Thread.return_value = mock_thread

        response = client.post(
            "/api/v1/videos/",
            json={
                "url": "https://example.com/video.mp4",
            },
            headers=auth_headers,
        )
        assert response.status_code == 201
        data = response.json()
        assert data["video_type"] == "mp4"
        assert data["status"] == "pending"

    def test_submit_video_unauthenticated(self, client):
        """Test submitting a video without authentication."""
        response = client.post(
            "/api/v1/videos/",
            json={"url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ"},
        )
        assert response.status_code == 403


class TestVideoList:
    """Tests for GET /api/v1/videos/"""

    def test_list_videos_empty(self, client, auth_headers):
        """Test listing videos when user has none."""
        response = client.get("/api/v1/videos/", headers=auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 0
        assert data["videos"] == []

    def test_list_videos_with_data(self, client, auth_headers, test_video):
        """Test listing videos when user has videos."""
        response = client.get("/api/v1/videos/", headers=auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 1
        assert len(data["videos"]) == 1
        assert data["videos"][0]["title"] == "Test Video"


class TestVideoGet:
    """Tests for GET /api/v1/videos/{video_id}"""

    def test_get_video_success(self, client, auth_headers, test_video):
        """Test getting a specific video."""
        response = client.get(
            f"/api/v1/videos/{test_video.id}",
            headers=auth_headers,
        )
        assert response.status_code == 200
        data = response.json()
        assert data["title"] == "Test Video"
        assert data["status"] == "ready"

    def test_get_video_not_found(self, client, auth_headers):
        """Test getting a video that doesn't exist."""
        import uuid
        response = client.get(
            f"/api/v1/videos/{uuid.uuid4()}",
            headers=auth_headers,
        )
        assert response.status_code == 404


class TestVideoDelete:
    """Tests for DELETE /api/v1/videos/{video_id}"""

    @patch("app.services.vector_store.delete_video_embeddings")
    def test_delete_video_success(self, mock_delete_embeddings, client, auth_headers, test_video):
        """Test deleting a video."""
        response = client.delete(
            f"/api/v1/videos/{test_video.id}",
            headers=auth_headers,
        )
        assert response.status_code == 204

    def test_delete_video_not_found(self, client, auth_headers):
        """Test deleting a video that doesn't exist."""
        import uuid
        response = client.delete(
            f"/api/v1/videos/{uuid.uuid4()}",
            headers=auth_headers,
        )
        assert response.status_code == 404
