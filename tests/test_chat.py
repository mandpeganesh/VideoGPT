"""Tests for chat/Q&A endpoints."""

import pytest
from unittest.mock import patch, MagicMock
import uuid

from app.models.video import VideoStatus


class TestChatQuery:
    """Tests for POST /api/v1/chat/{video_id}/query"""

    @patch("app.routers.chat.generate_answer")
    @patch("app.routers.chat.query_video_embeddings")
    def test_query_success(
        self, mock_query_embeddings, mock_generate, client, auth_headers, test_video
    ):
        """Test successful Q&A query."""
        mock_query_embeddings.return_value = [
            {
                "text": "Hello world this is a test",
                "start_time": 0.0,
                "end_time": 5.0,
                "chunk_index": 0,
                "distance": 0.1,
            }
        ]
        mock_generate.return_value = {
            "answer": "The video says hello world.",
            "sources": [
                {"text": "Hello world this is a test", "start_time": 0.0, "end_time": 5.0}
            ],
        }

        response = client.post(
            f"/api/v1/chat/{test_video.id}/query",
            json={"question": "What does the video say?"},
            headers=auth_headers,
        )
        assert response.status_code == 200
        data = response.json()
        assert "answer" in data
        assert data["answer"] == "The video says hello world."
        assert len(data["sources"]) > 0

    def test_query_video_not_found(self, client, auth_headers):
        """Test querying a nonexistent video."""
        response = client.post(
            f"/api/v1/chat/{uuid.uuid4()}/query",
            json={"question": "What is this about?"},
            headers=auth_headers,
        )
        assert response.status_code == 404

    def test_query_video_not_ready(self, client, auth_headers, test_video, db_session):
        """Test querying a video that hasn't finished processing."""
        test_video.status = VideoStatus.PROCESSING
        db_session.commit()

        response = client.post(
            f"/api/v1/chat/{test_video.id}/query",
            json={"question": "What is this about?"},
            headers=auth_headers,
        )
        assert response.status_code == 400
        assert "not ready" in response.json()["detail"]

    def test_query_unauthenticated(self, client, test_video):
        """Test querying without authentication."""
        response = client.post(
            f"/api/v1/chat/{test_video.id}/query",
            json={"question": "What is this about?"},
        )
        assert response.status_code == 403

    def test_query_empty_question(self, client, auth_headers, test_video):
        """Test querying with an empty question."""
        response = client.post(
            f"/api/v1/chat/{test_video.id}/query",
            json={"question": ""},
            headers=auth_headers,
        )
        assert response.status_code == 422


class TestChatHistory:
    """Tests for GET /api/v1/chat/{video_id}/history"""

    def test_get_history_empty(self, client, auth_headers, test_video):
        """Test getting chat history when there are no messages."""
        response = client.get(
            f"/api/v1/chat/{test_video.id}/history",
            headers=auth_headers,
        )
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 0
        assert data["messages"] == []

    def test_get_history_not_found(self, client, auth_headers):
        """Test getting history for a nonexistent video."""
        response = client.get(
            f"/api/v1/chat/{uuid.uuid4()}/history",
            headers=auth_headers,
        )
        assert response.status_code == 404


class TestClearHistory:
    """Tests for DELETE /api/v1/chat/{video_id}/history"""

    def test_clear_history(self, client, auth_headers, test_video):
        """Test clearing chat history."""
        response = client.delete(
            f"/api/v1/chat/{test_video.id}/history",
            headers=auth_headers,
        )
        assert response.status_code == 204

    def test_clear_history_not_found(self, client, auth_headers):
        """Test clearing history for a nonexistent video."""
        response = client.delete(
            f"/api/v1/chat/{uuid.uuid4()}/history",
            headers=auth_headers,
        )
        assert response.status_code == 404
