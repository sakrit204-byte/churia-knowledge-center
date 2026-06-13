"""
BRCRN Import Endpoints
"""

from fastapi import APIRouter

from app.worker.celery_app import (
    run_brcrn_import_task,
)

router = APIRouter()


@router.post("/start")
async def start_import():
    """
    Start BRCRN background import.
    """

    task = run_brcrn_import_task.delay()

    return {
        "message": "BRCRN import started",
        "task_id": task.id,
    }