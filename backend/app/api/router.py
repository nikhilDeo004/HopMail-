from fastapi import APIRouter

from app.api.v1 import (
    admin,
    analytics,
    auth,
    clients,
    dashboard,
    mails,
    notifications,
    oauth,
    profile,
    public,
    team,
)

api_router = APIRouter()

for router in (
    auth.router,
    clients.router,
    admin.router,
    profile.router,
    team.router,
    mails.router,
    dashboard.router,
    analytics.router,
    notifications.router,
    public.router,
    oauth.router,
):
    api_router.include_router(router)