"""Transcript extraction service - YouTube Transcript API + Whisper."""

import re
import os
import tempfile
import logging
from typing import Optional

from youtube_transcript_api import YouTubeTranscriptApi

logger = logging.getLogger(__name__)


def extract_youtube_video_id(url: str) -> Optional[str]:
    """Extract the video ID from various YouTube URL formats."""
    patterns = [
        r'(?:youtube\.com/watch\?v=)([\w-]+)',
        r'(?:youtu\.be/)([\w-]+)',
        r'(?:youtube\.com/embed/)([\w-]+)',
        r'(?:youtube\.com/shorts/)([\w-]+)',
    ]
    for pattern in patterns:
        match = re.search(pattern, url)
        if match:
            return match.group(1)
    return None


def get_youtube_transcript(url: str) -> list[dict]:
    """
    Extract transcript from a YouTube video using youtube-transcript-api.

    Tries English first, then falls back to any available language.

    Returns a list of dicts: [{"text": "...", "start": 0.0, "duration": 5.0}, ...]
    """
    video_id = extract_youtube_video_id(url)
    if not video_id:
        raise ValueError(f"Could not extract YouTube video ID from URL: {url}")

    api = YouTubeTranscriptApi()

    # Try English first
    try:
        transcript = api.fetch(video_id, languages=["en"])
        logger.info(f"Found English transcript for {video_id}")
        return transcript.to_raw_data()
    except Exception as e:
        logger.info(f"No English transcript for {video_id}, trying other languages: {e}")

    # Fall back to any available language
    try:
        transcript_list = api.list(video_id)
        available = list(transcript_list)
        if not available:
            raise ValueError(f"No transcripts available for video {video_id}")

        # Log available languages
        lang_info = [(t.language, t.language_code) for t in available]
        logger.info(f"Available transcripts for {video_id}: {lang_info}")

        # Fetch the first available transcript
        first = available[0]
        transcript = api.fetch(video_id, languages=[first.language_code])
        logger.info(f"Using {first.language} ({first.language_code}) transcript for {video_id}")
        return transcript.to_raw_data()
    except ValueError:
        raise
    except Exception as e:
        logger.error(f"Failed to get YouTube transcript for {video_id}: {e}")
        raise ValueError(f"Failed to extract YouTube transcript: {str(e)}")


def get_whisper_transcript(url: str) -> list[dict]:
    """
    Download video audio and transcribe using yt-dlp + OpenAI Whisper API.

    Works for YouTube videos without subtitles, hosted MP4s, and other video sources.
    Returns a list of dicts: [{"text": "...", "start": 0.0, "duration": 5.0}, ...]
    """
    import yt_dlp
    from openai import OpenAI
    from app.config import settings

    client = OpenAI(api_key=settings.OPENAI_API_KEY)

    with tempfile.TemporaryDirectory() as tmpdir:
        audio_path = os.path.join(tmpdir, "audio.mp3")

        # Download audio using yt-dlp
        ydl_opts = {
            'format': 'bestaudio/best',
            'outtmpl': os.path.join(tmpdir, 'audio.%(ext)s'),
            'postprocessors': [{
                'key': 'FFmpegExtractAudio',
                'preferredcodec': 'mp3',
                'preferredquality': '128',
            }],
            'quiet': True,
            'no_warnings': True,
        }

        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                ydl.download([url])
        except Exception as e:
            logger.error(f"Failed to download audio from {url}: {e}")
            raise ValueError(f"Failed to download audio: {str(e)}")

        # Find the downloaded audio file
        if not os.path.exists(audio_path):
            # Try to find any audio file in tmpdir
            for f in os.listdir(tmpdir):
                if f.endswith(('.mp3', '.m4a', '.wav', '.ogg')):
                    audio_path = os.path.join(tmpdir, f)
                    break

        if not os.path.exists(audio_path):
            raise ValueError("Failed to extract audio from video")

        # Transcribe with OpenAI Whisper API
        try:
            with open(audio_path, "rb") as audio_file:
                response = client.audio.transcriptions.create(
                    model="whisper-1",
                    file=audio_file,
                    response_format="verbose_json",
                    timestamp_granularities=["segment"],
                )
        except Exception as e:
            logger.error(f"Whisper transcription failed: {e}")
            raise ValueError(f"Whisper transcription failed: {str(e)}")

    # Convert Whisper response to our standard format
    segments = []
    if hasattr(response, 'segments') and response.segments:
        for segment in response.segments:
            segments.append({
                "text": segment.get("text", "").strip(),
                "start": segment.get("start", 0.0),
                "duration": segment.get("end", 0.0) - segment.get("start", 0.0),
            })
    else:
        # Fallback: return the full text as a single segment
        segments.append({
            "text": response.text.strip() if hasattr(response, 'text') else str(response),
            "start": 0.0,
            "duration": 0.0,
        })

    return segments


def extract_transcript(url: str, video_type: str) -> list[dict]:
    """
    Main entry point for transcript extraction.
    Tries YouTube transcript first for YouTube videos, falls back to Whisper.

    Returns a list of dicts: [{"text": "...", "start": 0.0, "duration": 5.0}, ...]
    """
    if video_type == "youtube":
        try:
            return get_youtube_transcript(url)
        except ValueError:
            logger.info(f"YouTube transcript unavailable for {url}, falling back to Whisper")
            return get_whisper_transcript(url)
    else:
        return get_whisper_transcript(url)


def format_transcript_text(segments: list[dict]) -> str:
    """Convert transcript segments to a single formatted text string."""
    lines = []
    for seg in segments:
        start = seg.get("start", 0.0)
        minutes = int(start // 60)
        seconds = int(start % 60)
        timestamp = f"[{minutes:02d}:{seconds:02d}]"
        lines.append(f"{timestamp} {seg['text']}")
    return "\n".join(lines)


def chunk_transcript(
    segments: list[dict],
    max_chunk_tokens: int = 500,
    overlap_tokens: int = 50,
) -> list[dict]:
    """
    Chunk transcript segments into larger pieces suitable for embedding.
    Each chunk contains multiple segments grouped together with timestamps.

    Returns: [{"text": "...", "start_time": 0.0, "end_time": 30.0, "chunk_index": 0}, ...]
    """
    chunks = []
    current_chunk_text = []
    current_chunk_start = 0.0
    current_chunk_end = 0.0
    current_token_count = 0
    chunk_index = 0

    for segment in segments:
        text = segment.get("text", "").strip()
        if not text:
            continue

        # Rough token estimation: ~4 chars per token
        segment_tokens = len(text) // 4

        if current_token_count + segment_tokens > max_chunk_tokens and current_chunk_text:
            # Save current chunk
            chunks.append({
                "text": " ".join(current_chunk_text),
                "start_time": current_chunk_start,
                "end_time": current_chunk_end,
                "chunk_index": chunk_index,
            })
            chunk_index += 1

            # Keep some overlap by retaining the last few segments
            overlap_text = []
            overlap_count = 0
            for t in reversed(current_chunk_text):
                if overlap_count + len(t) // 4 > overlap_tokens:
                    break
                overlap_text.insert(0, t)
                overlap_count += len(t) // 4

            current_chunk_text = overlap_text
            current_chunk_start = segment.get("start", 0.0)
            current_token_count = overlap_count

        if not current_chunk_text:
            current_chunk_start = segment.get("start", 0.0)

        current_chunk_text.append(text)
        current_chunk_end = segment.get("start", 0.0) + segment.get("duration", 0.0)
        current_token_count += segment_tokens

    # Don't forget the last chunk
    if current_chunk_text:
        chunks.append({
            "text": " ".join(current_chunk_text),
            "start_time": current_chunk_start,
            "end_time": current_chunk_end,
            "chunk_index": chunk_index,
        })

    return chunks
