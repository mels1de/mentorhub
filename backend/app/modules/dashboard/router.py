from fastapi import APIRouter

from app.modules.auth.dependencies import AdminUser, MenteeUser, MentorUser
from app.modules.dashboard.schemas import (
    AdminDashboard,
    MentorDashboard,
    PlatformStats,
    SessionStats,
)
from app.modules.dashboard.service import DashboardServiceDep

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/platform")
async def platform_stats(dashboard: DashboardServiceDep) -> PlatformStats:
    """Public numbers for the landing page, up to 5 minutes old."""
    return await dashboard.platform()


@router.get("/mentee")
async def mentee_dashboard(user: MenteeUser, dashboard: DashboardServiceDep) -> SessionStats:
    return await dashboard.mentee(user)


@router.get("/mentor")
async def mentor_dashboard(user: MentorUser, dashboard: DashboardServiceDep) -> MentorDashboard:
    return await dashboard.mentor(user)


@router.get("/admin")
async def admin_dashboard(_: AdminUser, dashboard: DashboardServiceDep) -> AdminDashboard:
    return await dashboard.admin()
