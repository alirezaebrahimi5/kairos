"""Account connections — read-only view of configured external providers.

Secrets live in environment variables; this endpoint exposes only the
*fact* that a provider is wired up (host + username) so the Settings
page can show the status badges. No write endpoints: reconfiguring
requires restart with new env vars.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.config import Settings, get_settings

router = APIRouter(prefix="/accounts", tags=["accounts"])


class AccountInfo(BaseModel):
    kind: str
    label: str
    server: str
    username: str
    enabled: bool


class AccountListResponse(BaseModel):
    accounts: list[AccountInfo]


@router.get("", response_model=AccountListResponse)
async def list_accounts(settings: Settings = Depends(get_settings)) -> AccountListResponse:
    out: list[AccountInfo] = []
    if settings.smtp_host and settings.smtp_username:
        out.append(
            AccountInfo(
                kind="smtp",
                label=f"SMTP · {settings.smtp_host}",
                server=f"{settings.smtp_host}:{settings.smtp_port}",
                username=settings.smtp_username,
                enabled=True,
            )
        )
    if settings.imap_enabled and settings.imap_host and settings.imap_username:
        out.append(
            AccountInfo(
                kind="imap",
                label=f"IMAP · {settings.imap_host}",
                server=f"{settings.imap_host}:{settings.imap_port}",
                username=settings.imap_username,
                enabled=True,
            )
        )
    if settings.caldav_enabled and settings.caldav_base_url:
        out.append(
            AccountInfo(
                kind="caldav",
                label="CalDAV",
                server=settings.caldav_base_url,
                username=settings.caldav_username or "",
                enabled=True,
            )
        )
    return AccountListResponse(accounts=out)
