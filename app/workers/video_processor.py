"""Video processing - transcribe, chunk, embed, and store.

Provides both a Celery task and a standalone function for thread-based fallback.
"""

import logging

from app.database import SessionLocal
from app.models import Video, VideoStatus  # import from package to register all models
from app.services.transcript import (
    extract_transcript,
    format_transcript_text,
    chunk_transcript,
)
from app.services.vector_store import store_video_embeddings

logger = logging.getLogger(__name__)


def _process_video(video_id: str) -> dict:
    """
    Core video processing logic (no Celery dependency).

    Steps:
        1. Update status to PROCESSING
        2. Extract transcript (YouTube API or Whisper)
        3. Chunk the transcript into segments
        4. Generate embeddings and store in ChromaDB
        5. Update status to READY (or ERROR on failure)

    Returns:
        dict with status and details
    """
    db = SessionLocal()
    try:
        # Fetch the video record
        video = db.query(Video).filter(Video.id == video_id).first()
        if not video:
            logger.error(f"Video {video_id} not found in database")
            return {"status": "error", "message": "Video not found"}

        # Update status to PROCESSING
        video.status = VideoStatus.PROCESSING
        db.commit()

        logger.info(f"Processing video {video_id}: {video.url}")

        # Step 1: Extract transcript
        logger.info(f"Extracting transcript for video {video_id}")
        segments = extract_transcript(video.url, video.video_type.value)

        if not segments:
            raise ValueError("No transcript segments extracted")

        # Store the full formatted transcript
        video.transcript = format_transcript_text(segments)

        # Calculate approximate duration from last segment
        if segments:
            last_seg = segments[-1]
            video.duration = last_seg.get("start", 0.0) + last_seg.get("duration", 0.0)

        # Step 2: Chunk the transcript
        logger.info(f"Chunking transcript for video {video_id}")
        chunks = chunk_transcript(segments)

        if not chunks:
            raise ValueError("No chunks generated from transcript")

        # Step 3: Generate embeddings and store in ChromaDB
        logger.info(f"Generating embeddings for video {video_id} ({len(chunks)} chunks)")
        store_video_embeddings(video_id, chunks)

        # Step 4: Update status to READY
        video.status = VideoStatus.READY
        video.error_message = None
        db.commit()

        logger.info(f"Video {video_id} processing complete")
        return {"status": "success", "video_id": video_id, "chunks": len(chunks)}

    except Exception as e:
        logger.error(f"Error processing video {video_id}: {e}")

        # Update video status to ERROR
        try:
            video = db.query(Video).filter(Video.id == video_id).first()
            if video:
                video.status = VideoStatus.ERROR
                video.error_message = str(e)[:500]
                db.commit()
        except Exception:
            db.rollback()

        return {"status": "error", "video_id": video_id, "message": str(e)}

    finally:
        db.close()


def process_video_thread(video_id: str) -> None:
    """
    Wrapper for running _process_video in a background thread.
    Logs the result but doesn't return it (thread target).
    """
    result = _process_video(video_id)
    if result.get("status") == "success":
        logger.info(f"Thread processing complete for video {video_id}: {result}")
    else:
        logger.error(f"Thread processing failed for video {video_id}: {result}")


# --- Celery task (only used when USE_CELERY=True) ---

try:
    from app.workers.celery_app import celery_app

    @celery_app.task(
        bind=True,
        name="process_video",
        max_retries=3,
        default_retry_delay=60,
    )
    def process_video_task(self, video_id: str):
        """Celery task wrapper around the core processing logic."""
        result = _process_video(video_id)

        if result.get("status") == "error" and self.request.retries < self.max_retries:
            raise self.retry(exc=Exception(result.get("message", "Unknown error")))

        return result

except Exception as e:
    logger.warning(f"Celery task registration skipped (Celery not available): {e}")
    process_video_task = None
