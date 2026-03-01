"""Celery application configuration."""

from celery import Celery

from app.config import settings

celery_app = Celery(
    "videogpt",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL,
    include=["app.workers.video_processor"],
)

# Celery configuration
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    worker_pool="solo",
    worker_concurrency=1,
    # Retry configuration
    task_default_retry_delay=60,
    task_max_retries=3,
)
