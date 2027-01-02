# SPDX-License-Identifier: Apache-2.0
"""The connection to the town website, for the settings screen of the request pile."""
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict
from sqlalchemy.ext.asyncio import AsyncSession
from townlight_records.audit.logger import write_audit_log
from townlight_records.database import get_async_session
from townlight_records.desktop_bridge.request_pile_router import pile_user

from townlight_runtime import website_pause

router = APIRouter(prefix="/desktop/v1/request-pile/website", tags=["request-pile"])


class Resume(BaseModel):
    model_config = ConfigDict(extra="forbid")
    checked: Literal[True]


@router.get("/connection")
def connection(request: Request, _actor=Depends(pile_user)):
    return request.app.state.desktop_records_website.snapshot()


@router.post("/resume")
async def resume(_data: Resume, request: Request, actor=Depends(pile_user),
                 session: AsyncSession = Depends(get_async_session)):
    """A person checked the restored data. The website may connect again."""
    path = website_pause.pause_file()
    if path is not None and path.exists():
        # The note first: the connection never comes back without a name beside it.
        await write_audit_log(
            session=session, action="records-website-connected-after-restore",
            resource_type="website_connection", resource_id="town-website", user_id=actor.id,
            details={"native_role": request.state.native_role}, commit=True)
        try:
            website_pause.resume()
        except OSError:
            raise HTTPException(503, "Townlight could not turn the website connection on. Try again.") from None
    return request.app.state.desktop_records_website.snapshot()
