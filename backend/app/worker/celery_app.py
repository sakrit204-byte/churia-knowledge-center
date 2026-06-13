"""
BRCRN Knowledge Center — Celery Worker

Background task system for:

- AI processing
- Email dispatch
- Legacy BRCRN imports
- PDF processing
- Embeddings
- Scheduled sync jobs

Run Worker:
celery -A app.worker.celery_app.celery_app worker --loglevel=info

Run Beat Scheduler:
celery -A app.worker.celery_app.celery_app beat --loglevel=info
"""

from __future__ import annotations

import asyncio

from celery import Celery
from celery.schedules import crontab
from celery.utils.log import get_task_logger

from app.core.config import settings

logger = get_task_logger(__name__)

# ─────────────────────────────────────────────
# CELERY APP
# ─────────────────────────────────────────────

celery_app = Celery(
    "brcrn_worker",

    broker=settings.CELERY_BROKER_URL,

    backend=settings.CELERY_RESULT_BACKEND,
)

# ─────────────────────────────────────────────
# CELERY CONFIG
# ─────────────────────────────────────────────

celery_app.conf.update(

    task_serializer="json",

    accept_content=["json"],

    result_serializer="json",

    timezone="Asia/Kathmandu",

    enable_utc=True,

    task_track_started=True,

    task_acks_late=True,

    worker_prefetch_multiplier=1,

    result_expires=3600,

    broker_connection_retry_on_startup=True,

    task_time_limit=60 * 20,

    task_soft_time_limit=60 * 15,

    # ─────────────────────────────────────────
    # QUEUES
    # ─────────────────────────────────────────

    task_routes={

        # AI
        "app.worker.tasks.process_ai_for_content": {
            "queue": "ai",
        },

        # EMAILS
        "app.worker.tasks.send_email_task": {
            "queue": "email",
        },

        # IMPORTS
        "app.worker.tasks.run_brcrn_import_task": {
            "queue": "imports",
        },

        # PDF
        "app.worker.tasks.process_pdf_task": {
            "queue": "pdf",
        },

        # EMBEDDINGS
        "app.worker.tasks.generate_embedding_task": {
            "queue": "embeddings",
        },
    },

    # ─────────────────────────────────────────
    # OPTIONAL SCHEDULED TASKS
    # ─────────────────────────────────────────

    beat_schedule={

        # Daily BRCRN sync
        "daily-brcrn-sync": {

            "task":
            "app.worker.tasks.run_brcrn_import_task",

            "schedule":
            crontab(hour=2, minute=0),
        },
    },
)

# ─────────────────────────────────────────────
# ASYNC HELPER
# ─────────────────────────────────────────────

def run_async(coro):
    """
    Run async coroutine safely from Celery sync task.
    """

    loop = asyncio.new_event_loop()

    asyncio.set_event_loop(loop)

    try:

        return loop.run_until_complete(coro)

    finally:

        loop.close()

# ─────────────────────────────────────────────
# AI TASK
# ─────────────────────────────────────────────

@celery_app.task(
    name="app.worker.tasks.process_ai_for_content",

    bind=True,

    max_retries=3,

    default_retry_delay=60,

    queue="ai",
)
def process_ai_for_content(
    self,
    content_id: str,
):
    """
    Trigger AI summarisation/tagging pipeline.
    """

    logger.info(
        f"Starting AI processing for content {content_id}"
    )

    try:

        from app.services.ai_service import (
            trigger_ai_processing,
        )

        run_async(
            trigger_ai_processing(content_id)
        )

        logger.info(
            f"AI processing complete for {content_id}"
        )

    except Exception as exc:

        logger.error(
            f"AI processing failed for {content_id}: {exc}"
        )

        raise self.retry(exc=exc)

# ─────────────────────────────────────────────
# EMAIL TASK
# ─────────────────────────────────────────────

@celery_app.task(
    name="app.worker.tasks.send_email_task",

    bind=True,

    max_retries=3,

    default_retry_delay=30,

    queue="email",
)
def send_email_task(
    self,
    email_type: str,
    **kwargs,
):
    """
    Generic email sender.
    """

    logger.info(
        f"Sending email task: {email_type}"
    )

    try:

        from app.services import email_service

        fn = getattr(
            email_service,
            email_type,
            None,
        )

        if fn is None:

            logger.error(
                f"Unknown email type: {email_type}"
            )

            return

        run_async(
            fn(**kwargs)
        )

        logger.info(
            f"Email sent: {email_type}"
        )

    except Exception as exc:

        logger.error(
            f"Email send failed ({email_type}): {exc}"
        )

        raise self.retry(exc=exc)

# ─────────────────────────────────────────────
# BRCRN IMPORT TASK
# ─────────────────────────────────────────────

@celery_app.task(
    name="app.worker.tasks.run_brcrn_import_task",

    bind=True,

    max_retries=2,

    default_retry_delay=120,

    queue="imports",
)
def run_brcrn_import_task(self):
    """
    Background legacy BRCRN import task.
    """

    logger.info(
        "Starting BRCRN import task"
    )

    try:

        from app.services.imports.run_importer import run

        run()

        logger.info(
            "BRCRN import completed"
        )

    except Exception as exc:

        logger.error(
            f"BRCRN import failed: {exc}"
        )

        raise self.retry(exc=exc)

# ─────────────────────────────────────────────
# PDF TASK PLACEHOLDER
# ─────────────────────────────────────────────

@celery_app.task(
    name="app.worker.tasks.process_pdf_task",

    queue="pdf",
)
def process_pdf_task(
    file_path: str,
):
    """
    Future PDF extraction task.
    """

    logger.info(
        f"PDF processing queued: {file_path}"
    )

# ─────────────────────────────────────────────
# EMBEDDING TASK PLACEHOLDER
# ─────────────────────────────────────────────

@celery_app.task(
    name="app.worker.tasks.generate_embedding_task",

    queue="embeddings",
)
def generate_embedding_task(
    content_id: str,
):
    """
    Future vector embedding generation task.
    """

    logger.info(
        f"Embedding generation queued: {content_id}"
    )