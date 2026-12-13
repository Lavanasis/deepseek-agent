"""API 汇总路由：把各业务模块的子路由挂到统一前缀下。"""

from fastapi import APIRouter

from app.api.routes import (
    cases,
    conversations,
    evidence,
    health,
    media,
    messages,
    sessions,
    users,
)

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(users.router)
api_router.include_router(sessions.router)
api_router.include_router(conversations.router)
api_router.include_router(messages.router)
api_router.include_router(media.router)
api_router.include_router(cases.router)
api_router.include_router(evidence.router)
