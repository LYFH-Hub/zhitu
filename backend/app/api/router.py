from fastapi import APIRouter, Depends

from app.api import auth, feedback, health, interviews, reports, resumes, roles
from app.api.dependencies import enforce_rate_limit

api_router = APIRouter(dependencies=[Depends(enforce_rate_limit)])
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(resumes.router)
api_router.include_router(roles.router)
api_router.include_router(interviews.router)
api_router.include_router(feedback.router)
api_router.include_router(reports.router)
