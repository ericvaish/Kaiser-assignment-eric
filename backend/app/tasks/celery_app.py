"""Celery application configuration."""
from celery import Celery
from app.core.config import settings

# Create Celery app
celery_app = Celery(
    "healthcare_scheduler",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL,
    include=["app.tasks.scheduling_tasks"]
)

# Celery configuration
celery_app.conf.update(
    # Task settings
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="America/Los_Angeles",
    enable_utc=True,
    
    # Task execution settings
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    
    # Result settings
    result_expires=3600,  # Results expire after 1 hour
    
    # Worker settings
    worker_prefetch_multiplier=1,
    worker_concurrency=4,
    
    # Task routing
    task_routes={
        "app.tasks.scheduling_tasks.optimize_daily_schedule": {"queue": "optimization"},
        "app.tasks.scheduling_tasks.handle_*": {"queue": "events"},
    },
    
    # Rate limiting
    task_annotations={
        "app.tasks.scheduling_tasks.optimize_daily_schedule": {
            "rate_limit": "10/m"  # Max 10 optimizations per minute
        }
    }
)

# Optional: Configure periodic tasks (Celery Beat)
celery_app.conf.beat_schedule = {
    # Pre-optimize tomorrow's schedule every night at 10 PM
    "pre-optimize-tomorrow": {
        "task": "app.tasks.scheduling_tasks.optimize_daily_schedule",
        "schedule": 72000,  # Every 20 hours (just an example)
        "kwargs": {"date_offset_days": 1}
    }
}


