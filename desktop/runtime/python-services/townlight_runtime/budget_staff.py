from __future__ import annotations

import re
from dataclasses import asdict
from datetime import datetime, timezone
from decimal import ROUND_HALF_EVEN, Decimal
from typing import Annotated, Any, Mapping
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field, StrictBool
from sqlalchemy import select

from townlight_budget.adoption import budget_revisions, revision_content
from townlight_budget.budget_import import parse_budget_csv
from townlight_budget.hearing_packet import build_hearing_packet_checklist
from townlight_budget.narrative import draft_budget_narrative
from townlight_budget.resident_summary import draft_resident_summary
from townlight_records.auth.native_identity import mapped_native_actor
from townlight_records.models.user import User

from .municipal_staff import Db, audit, rows

router = APIRouter(prefix="/desktop/v1/municipal-staff/budget")

_DIGEST_RE = re.compile(r"[0-9a-f]{64}")
_CENT = Decimal("1")


def _cents_from_dollars(value: object) -> int:
    """Return whole cents for a dollar amount without any float math.

    The installer ships the old Budget (dollar amounts, possibly JSON floats)
    until the Phase 2 release, so both shapes have to be accepted. A float is
    parsed through its decimal text form, never used as a binary amount.
    """
    if isinstance(value, bool):
        raise TypeError("budget amount must be a number or decimal string, not bool")
    if isinstance(value, int):
        return value * 100
    amount = Decimal(str(value).strip())
    if not amount.is_finite():
        raise ValueError(f"budget amount must be finite, got {value!r}")
    try:
        from townlight_core.money import Money
    except ImportError:  # old Core shipped with the installer
        return int((amount * 100).quantize(_CENT, rounding=ROUND_HALF_EVEN))
    return Money.from_decimal(amount).cents


def cents_to_dollars(cents: int) -> Decimal:
    """Render whole cents as an exact dollar ``Decimal`` (never a float)."""
    try:
        from townlight_core.money import Money
    except ImportError:  # old Core shipped with the installer
        return Decimal(cents) / 100
    return Money.from_cents(cents).to_decimal()


def line_cents(line: Mapping[str, Any], cents_key: str, amount_key: str) -> int:
    """Read one stored line amount as whole cents from either Budget shape.

    The new Budget stores ``*_cents`` integers; the old one stored dollar
    ``*_amount`` values. Both are normalized to whole cents exactly.
    """
    cents = line.get(cents_key)
    if isinstance(cents, int) and not isinstance(cents, bool):
        return cents
    return _cents_from_dollars(line.get(amount_key, 0))


class ImportPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    fiscal_year: int = Field(ge=1900, le=2200)
    csv_text: str = Field(min_length=1, max_length=1_048_576)


class ReviewPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    content_sha256: str = Field(min_length=64, max_length=64)
    confirmed: StrictBool


async def budget_actor(
    request: Request,
    session: Db,
    proof: str | None = Header(default=None, alias="X-Townlight-Session"),
) -> User:
    return await mapped_native_actor(request, session, proof, "townlight_budget")


ActorDep = Annotated[User, Depends(budget_actor)]


async def _readback(session: Db, revision_id: UUID) -> dict[str, Any]:
    statement = select(*budget_revisions.c).where(budget_revisions.c.id == revision_id)
    row = (await session.execute(statement)).mappings().one_or_none()
    if row is None:
        raise HTTPException(status_code=404, detail="revision not found")
    item = dict(row)
    item["prior_year_total_cents_exact"] = str(item["prior_year_total_cents"])
    item["proposed_total_cents_exact"] = str(item["proposed_total_cents"])
    return item


async def budget_reader(
    request: Request,
    session: Db,
    proof: str | None = Header(default=None, alias="X-Townlight-Session"),
) -> User:
    if "townlight_budget" not in request.app.state.desktop_enabled_modules:
        raise HTTPException(status_code=403, detail="Townlight budget module is not enabled")
    return await mapped_native_actor(request, session, proof, "townlight_meetings")


BudgetReader = Annotated[User, Depends(budget_reader)]


@router.get("")
async def list_revisions(session: Db, actor: BudgetReader):
    statement = (
        select(*budget_revisions.c)
        .order_by(budget_revisions.c.imported_at.desc())
        .limit(40)
    )
    items = await rows(session, statement)
    for item in items:
        item.pop("lines", None)
    return items


@router.get("/{revision_id}")
async def get_revision(revision_id: UUID, session: Db, actor: BudgetReader):
    revision = await _readback(session, revision_id)
    items = [
        {
            "account": line["account_code"],
            "prior_amount": cents_to_dollars(
                line_cents(line, "prior_year_cents", "prior_year_amount")
            ),
            "current_amount": cents_to_dollars(
                line_cents(line, "proposed_cents", "proposed_amount")
            ),
        }
        for line in revision["lines"]
    ]
    narrative = draft_budget_narrative("All departments", [], items)
    finance_review_count = sum(
        1 for variance in narrative.variances
        if variance.review_note.startswith("Finance review required")
    )
    title = f"Fiscal year {revision['fiscal_year']} budget"
    required_items = ["Include the finance-reviewed budget revision."]
    packet = build_hearing_packet_checklist(title, required_items)
    facts = [
        f"Fiscal year: {revision['fiscal_year']}",
        f"Line items: {len(revision['lines'])}",
    ]
    summary = draft_resident_summary(title, facts)
    variance_sentence = f"Finance review required for {finance_review_count} variance(s)."
    advisory = ["Budget Narrative"]
    advisory.extend(narrative.sections)
    advisory.append("Variances")
    advisory.append(variance_sentence)
    advisory.append("Hearing Packet Checklist")
    advisory.extend(packet.checklist)
    advisory.append("Resident Summary")
    advisory.extend(summary.bullets)
    revision["advisory_workpaper"] = advisory
    return revision


@router.post("/import")
async def import_revision(payload: ImportPayload, session: Db, actor: ActorDep):
    parsed = parse_budget_csv(payload.csv_text)
    if parsed.errors or not parsed.lines:
        return {"errors": [asdict(error) for error in parsed.errors]}

    canonical, digest = revision_content(payload.fiscal_year, parsed)
    revision_id = uuid4()
    imported_at = datetime.now(timezone.utc)

    await session.execute(
        budget_revisions.insert().values(
            **canonical,
            id=revision_id,
            content_sha256=digest,
            imported_by=actor.id,
            imported_at=imported_at,
        )
    )
    await audit(session, actor, "import", "budget_revision", revision_id)
    return await _readback(session, revision_id)


@router.post("/{revision_id}/review")
async def review_revision(
    revision_id: UUID,
    payload: ReviewPayload,
    session: Db,
    actor: ActorDep,
):
    if not payload.confirmed:
        raise HTTPException(status_code=422, detail="confirmation required")

    if _DIGEST_RE.fullmatch(payload.content_sha256) is None:
        raise HTTPException(
            status_code=422,
            detail="content_sha256 must be 64 lowercase hexadecimal characters",
        )

    statement = (
        select(
            budget_revisions.c.content_sha256,
            budget_revisions.c.finance_reviewed_at,
        )
        .where(budget_revisions.c.id == revision_id)
        .with_for_update()
    )
    row = (await session.execute(statement)).mappings().one_or_none()
    if row is None:
        raise HTTPException(status_code=404, detail="revision not found")

    row = dict(row)
    if payload.content_sha256 != row["content_sha256"]:
        raise HTTPException(status_code=409, detail="content_sha256 mismatch")

    if row["finance_reviewed_at"] is None:
        reviewed_at = datetime.now(timezone.utc)
        await session.execute(
            budget_revisions.update()
            .where(budget_revisions.c.id == revision_id)
            .values(
                finance_reviewed_at=reviewed_at,
                finance_reviewed_by=actor.id,
            )
        )
        await audit(session, actor, "review", "budget_revision", revision_id)

    return await _readback(session, revision_id)
