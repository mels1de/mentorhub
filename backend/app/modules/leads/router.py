from collections.abc import AsyncIterator
from datetime import timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from fastapi.responses import StreamingResponse

from app.core.pagination import Page
from app.core.rate_limit import rate_limit
from app.modules.auth.dependencies import AdminUser
from app.modules.captcha.dependencies import captcha
from app.modules.leads.schemas import (
    LeadCreate,
    LeadListParams,
    LeadRead,
    LeadReceived,
    Unsubscribe,
)
from app.modules.leads.service import LeadServiceDep

router = APIRouter(prefix="/leads", tags=["leads"])
admin_router = APIRouter(prefix="/admin/leads", tags=["leads"])

LIMIT_LEADS = Depends(rate_limit("leads", limit=5, window=timedelta(minutes=10)))
CAPTCHA_LEAD = Depends(captcha("lead"))
CSV_COLUMNS = (
    "created_at", "name", "email", "goal", "topic", "intent", "utm_source", "utm_medium",
    "utm_campaign", "consent_at", "followups_sent", "unsubscribed_at",
)  # fmt: skip


@router.post("", status_code=status.HTTP_202_ACCEPTED, dependencies=[LIMIT_LEADS, CAPTCHA_LEAD])
async def capture_lead(data: LeadCreate, leads: LeadServiceDep) -> LeadReceived:
    """Ask to be matched with a mentor, without an account. Always 202, known email or not."""
    await leads.capture(data)
    return LeadReceived()


@router.post("/unsubscribe", status_code=status.HTTP_204_NO_CONTENT)
async def unsubscribe(data: Unsubscribe, leads: LeadServiceDep) -> None:
    """POST from the page the email links to: mail scanners prefetch links with GET."""
    await leads.unsubscribe(data.lead, data.token)


@admin_router.get("")
async def list_leads(
    _: AdminUser, params: Annotated[LeadListParams, Query()], leads: LeadServiceDep
) -> Page[LeadRead]:
    return await leads.page(params)


@admin_router.get("/export.csv", response_class=StreamingResponse)
async def export_leads(_: AdminUser, leads: LeadServiceDep) -> StreamingResponse:
    """Every lead as CSV, streamed row by row so a large table never sits in memory."""
    return StreamingResponse(
        _csv(leads.stream()),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="leads.csv"'},
    )


async def _csv(rows: AsyncIterator[object]) -> AsyncIterator[str]:
    yield ",".join(CSV_COLUMNS) + "\r\n"
    async for lead in rows:
        yield ",".join(_cell(getattr(lead, column)) for column in CSV_COLUMNS) + "\r\n"


def _cell(value: object) -> str:
    text = "" if value is None else str(value)
    # A cell starting with = + - @ would run as a formula in Excel (CSV injection).
    if text[:1] in ("=", "+", "-", "@", "\t", "\r"):
        text = "'" + text
    return '"' + text.replace('"', '""') + '"'
