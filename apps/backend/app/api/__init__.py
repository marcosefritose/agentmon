"""API router configuration."""

from fastapi import APIRouter

from app.api.agents import router as agents_router
from app.api.auth import router as auth_router
from app.api.execute import router as execute_router
from app.api.feedback import router as feedback_router
from app.api.runs import router as runs_router
from app.api.steps import router as steps_router

router = APIRouter()

router.include_router(auth_router)
router.include_router(agents_router)
router.include_router(execute_router)
router.include_router(runs_router)
router.include_router(steps_router)
router.include_router(feedback_router)
