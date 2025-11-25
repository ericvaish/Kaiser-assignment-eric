"""Celery tasks for background processing."""
from app.tasks.celery_app import celery_app
from app.tasks.scheduling_tasks import (
    optimize_daily_schedule,
    handle_cancellation,
    handle_new_request,
    handle_provider_unavailable
)

__all__ = [
    "celery_app",
    "optimize_daily_schedule",
    "handle_cancellation",
    "handle_new_request",
    "handle_provider_unavailable"
]


