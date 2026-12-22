from fastapi import APIRouter

from app.api.v1.assistant import router as assistant_router
from app.api.v1.calculator import router as calculator_router
from app.api.v1.cats import router as cats_router
from app.api.v1.foods import router as foods_router
from app.api.v1.health import router as health_router
from app.api.v1.knowledge import router as knowledge_router
from app.api.v1.plans import router as plans_router
from app.api.v1.tracking import router as tracking_router

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(health_router)
api_router.include_router(calculator_router)
api_router.include_router(foods_router)
api_router.include_router(cats_router)
api_router.include_router(plans_router)
api_router.include_router(knowledge_router)
api_router.include_router(assistant_router)
api_router.include_router(tracking_router)
