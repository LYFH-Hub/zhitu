from celery import Celery

from app.core.config import get_settings

settings = get_settings()
celery_app = Celery(
    "career_interviewer",
    broker=settings.task_broker_url,
    backend=settings.task_result_backend,
    include=["app.tasks.resume"],
)
celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="Asia/Shanghai",
    task_track_started=True,
    broker_connection_retry_on_startup=True,
)
