from fastapi import APIRouter

from app.api.v1.calculator import router as calculator_router
from app.api.v1.foods import router as foods_router
from app.api.v1.health import router as health_router

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(health_router)
api_router.include_router(calculator_router)
api_router.include_router(foods_router)
