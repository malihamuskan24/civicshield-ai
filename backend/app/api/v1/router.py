from fastapi import APIRouter

from app.api.v1.admin import router as admin_router
from app.api.v1.citizens import router as citizens_router
from app.api.v1.public_issues import router as public_issues_router

api_router = APIRouter()
api_router.include_router(public_issues_router)
api_router.include_router(citizens_router)
api_router.include_router(admin_router)
