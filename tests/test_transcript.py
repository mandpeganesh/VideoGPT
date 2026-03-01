"""Tests for transcript extraction utilities."""

import pytest
from app.services.transcript import (
    extract_youtube_video_id,
    chunk_transcript,
    format_transcript_text,
)


class TestYouTubeVideoIdExtraction:
    """Tests for YouTube video ID extraction."""

    def test_standard_url(self):
        """Test standard YouTube watch URL."""
        url = "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
        assert extract_youtube_video_id(url) == "dQw4w9WgXcQ"

    def test_short_url(self):
        """Test YouTube short URL."""
        url = "https://youtu.be/dQw4w9WgXcQ"
        assert extract_youtube_video_id(url) == "dQw4w9WgXcQ"

    def test_embed_url(self):
        """Test YouTube embed URL."""
        url = "https://www.youtube.com/embed/dQw4w9WgXcQ"
        assert extract_youtube_video_id(url) == "dQw4w9WgXcQ"

    def test_shorts_url(self):
        """Test YouTube Shorts URL."""
        url = "https://www.youtube.com/shorts/dQw4w9WgXcQ"
        assert extract_youtube_video_id(url) == "dQw4w9WgXcQ"

    def test_invalid_url(self):
        """Test non-YouTube URL returns None."""
        url = "https://example.com/video.mp4"
        assert extract_youtube_video_id(url) is None

    def test_url_without_protocol(self):
        """Test URL without https:// prefix."""
        url = "youtube.com/watch?v=dQw4w9WgXcQ"
        assert extract_youtube_video_id(url) == "dQw4w9WgXcQ"


class TestTranscriptChunking:
    """Tests for transcript chunking."""

    def test_basic_chunking(self):
        """Test chunking of transcript segments."""
        segments = [
            {"text": "Hello world " * 50, "start": 0.0, "duration": 5.0},
            {"text": "This is a test " * 50, "start": 5.0, "duration": 5.0},
            {"text": "More content here " * 50, "start": 10.0, "duration": 5.0},
        ]
        chunks = chunk_transcript(segments, max_chunk_tokens=200)
        assert len(chunks) > 0
        assert all("text" in c and "start_time" in c and "end_time" in c for c in chunks)

    def test_empty_segments(self):
        """Test chunking with no segments."""
        chunks = chunk_transcript([])
        assert chunks == []

    def test_single_segment(self):
        """Test chunking with one segment."""
        segments = [{"text": "Hello world", "start": 0.0, "duration": 5.0}]
        chunks = chunk_transcript(segments)
        assert len(chunks) == 1
        assert chunks[0]["text"] == "Hello world"
        assert chunks[0]["chunk_index"] == 0

    def test_chunk_index_sequential(self):
        """Test that chunk indices are sequential."""
        segments = [
            {"text": "Word " * 200, "start": float(i * 5), "duration": 5.0}
            for i in range(10)
        ]
        chunks = chunk_transcript(segments, max_chunk_tokens=100)
        for i, chunk in enumerate(chunks):
            assert chunk["chunk_index"] == i


class TestFormatTranscript:
    """Tests for transcript formatting."""

    def test_format_with_timestamps(self):
        """Test formatting transcript segments with timestamps."""
        segments = [
            {"text": "Hello", "start": 0.0, "duration": 5.0},
            {"text": "World", "start": 65.0, "duration": 5.0},
        ]
        result = format_transcript_text(segments)
        assert "[00:00] Hello" in result
        assert "[01:05] World" in result

    def test_format_empty(self):
        """Test formatting empty transcript."""
        result = format_transcript_text([])
        assert result == ""
