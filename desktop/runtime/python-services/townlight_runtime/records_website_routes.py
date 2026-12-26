# SPDX-License-Identifier: Apache-2.0
"""The connection to the town website, for the settings screen of the request pile."""
from fastapi import APIRouter, Depends, Request
from townlight_records.desktop_bridge.request_pile_router import pile_user

router = APIRouter(prefix="/desktop/v1/request-pile/website", tags=["request-pile"])


@router.get("/connection")
def connection(request: Request, _actor=Depends(pile_user)):
    return request.app.state.desktop_records_website.snapshot()
