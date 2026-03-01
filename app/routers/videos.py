"""Video router - CRUD operations for video management."""

import logging
import re
import threading
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models.user import User
from app.models.video import Video, VideoStatus, VideoType
from app.schemas.video import VideoCreate, VideoResponse, VideoListResponse, VideoStatusResponse
from app.utils.dependencies import get_current_user
from app.workers.video_processor import process_video_task, process_video_thread

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/videos", tags=["Videos"])

# Regex patterns for URL type detection
YOUTUBE_PATTERNS = [
    r'(https?://)?(www\.)?youtube\.com/watch\?v=[\w-]+',
    r'(https?://)?(www\.)?youtu\.be/[\w-]+',
    r'(https?://)?(www\.)?youtube\.com/embed/[\w-]+',
    r'(https?://)?(www\.)?youtube\.com/shorts/[\w-]+',
]


def detect_video_type(url: str) -> VideoType:
    """Detect the video type from the URL."""
    for pattern in YOUTUBE_PATTERNS:
        if re.match(pattern, url):
            return VideoType.YOUTUBE
    if url.lower().endswith('.mp4'):
        return VideoType.MP4
    return VideoType.OTHER


@router.post("/", response_model=VideoResponse, status_code=status.HTTP_201_CREATED)
def submit_video(
    video_data: VideoCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Submit a video URL for processing.
    The video will be queued for transcript extraction and embedding.
    """
    video_type = detect_video_type(video_data.url)

    video = Video(
        user_id=current_user.id,
        url=video_data.url,
        title=video_data.title,
        video_type=video_type,
        status=VideoStatus.PENDING,
    )
    db.add(video)
    db.commit()
    db.refresh(video)

    # Dispatch background processing task
    video_id_str = str(video.id)
    if settings.USE_CELERY and process_video_task is not None:
        logger.info(f"Dispatching video {video_id_str} to Celery worker")
        process_video_task.delay(video_id_str)
    else:
        logger.info(f"Dispatching video {video_id_str} to background thread")
        thread = threading.Thread(
            target=process_video_thread,
            args=(video_id_str,),
            daemon=True,
        )
        thread.start()

    return video


@router.get("/", response_model=VideoListResponse)
def list_videos(
    page: int = Query(1, ge=1, description="Page number"),
    per_page: int = Query(10, ge=1, le=100, description="Items per page"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List all videos for the authenticated user with pagination."""
    query = db.query(Video).filter(Video.user_id == current_user.id)
    total = query.count()
    videos = (
        query.order_by(Video.created_at.desc())
        .offset((page - 1) * per_page)
        .limit(per_page)
        .all()
    )
    return VideoListResponse(
        videos=[VideoResponse.model_validate(v) for v in videos],
        total=total,
        page=page,
        per_page=per_page,
    )


@router.get("/{video_id}", response_model=VideoResponse)
def get_video(
    video_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get details of a specific video."""
    video = (
        db.query(Video)
        .filter(Video.id == video_id, Video.user_id == current_user.id)
        .first()
    )
    if not video:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Video not found",
        )
    return video


@router.get("/{video_id}/status", response_model=VideoStatusResponse)
def get_video_status(
    video_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get the processing status of a specific video."""
    video = (
        db.query(Video)
        .filter(Video.id == video_id, Video.user_id == current_user.id)
        .first()
    )
    if not video:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Video not found",
        )
    return VideoStatusResponse(
        id=video.id,
        status=video.status.value,
        error_message=video.error_message,
    )


@router.delete("/{video_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_video(
    video_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Delete a video and all its associated data."""
    video = (
        db.query(Video)
        .filter(Video.id == video_id, Video.user_id == current_user.id)
        .first()
    )
    if not video:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Video not found",
        )

    # Remove video embeddings from ChromaDB
    from app.services.vector_store import delete_video_embeddings
    try:
        delete_video_embeddings(str(video_id))
    except Exception:
        pass  # Don't fail deletion if vector store cleanup fails

    db.delete(video)
    db.commit()
    return None
