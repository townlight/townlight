"""The runtime Budget screens keep money in whole cents.

The installer may still carry the old Budget (dollar amounts, possibly JSON
floats) until the Phase 2 release, so the runtime has to read either shape and
must never do money math in ``float``.
"""

from __future__ import annotations

import asyncio
from decimal import Decimal
from pathlib import Path

import pytest

from townlight_budget.line_item_analysis import analyze_line_items
from townlight_budget.narrative import draft_budget_narrative
from townlight_runtime import budget_staff

RUNTIME_DIR = Path(__file__).resolve().parents[1] / "townlight_runtime"
MONEY_FILES = (
    "budget_staff.py",
    "budget_export.py",
    "budget_hearing.py",
    "budget_publication.py",
    "budget_council.py",
    "budget_vote.py",
)


def test_new_budget_shape_reads_whole_cents():
    line = {"prior_year_cents": 100_010, "proposed_cents": 99_999}
    assert budget_staff.line_cents(line, "prior_year_cents", "prior_year_amount") == 100_010
    assert budget_staff.line_cents(line, "proposed_cents", "proposed_amount") == 99_999


def test_old_float_shape_gives_the_same_cents():
    line = {"prior_year_amount": 1000.10, "proposed_amount": 999.99}
    assert budget_staff.line_cents(line, "prior_year_cents", "prior_year_amount") == 100_010
    assert budget_staff.line_cents(line, "proposed_cents", "proposed_amount") == 99_999


def test_new_budget_items_round_trip_as_cents():
    line = {"account_code": "01-100", "prior_year_cents": 100_010, "proposed_cents": 99_999}
    item = {
        "account": line["account_code"],
        "prior_amount": budget_staff.cents_to_dollars(
            budget_staff.line_cents(line, "prior_year_cents", "prior_year_amount")
        ),
        "current_amount": budget_staff.cents_to_dollars(
            budget_staff.line_cents(line, "proposed_cents", "proposed_amount")
        ),
    }
    (variance,) = analyze_line_items([item])
    assert variance.prior_cents == 100_010
    assert variance.current_cents == 99_999
    assert variance.variance_cents == -11
    assert variance.current_amount == Decimal("999.99")
    assert variance.prior_amount == Decimal("1000.10")


def test_old_float_input_gives_the_same_cents():
    line = {"prior_year_amount": 1000.10, "proposed_amount": 999.99}
    item = {
        "account": "01-100",
        "prior_amount": budget_staff.cents_to_dollars(
            budget_staff.line_cents(line, "prior_year_cents", "prior_year_amount")
        ),
        "current_amount": budget_staff.cents_to_dollars(
            budget_staff.line_cents(line, "proposed_cents", "proposed_amount")
        ),
    }
    (variance,) = analyze_line_items([item])
    assert variance.prior_cents == 100_010
    assert variance.current_cents == 99_999
    assert variance.variance_cents == -11


def test_point_one_plus_point_two_sum_is_exact():
    assert budget_staff._cents_from_dollars(0.1) + budget_staff._cents_from_dollars(0.2) == 30
    items = [
        {"account": "a", "prior_amount": 0, "current_amount": Decimal("0.1")},
        {"account": "b", "prior_amount": 0, "current_amount": Decimal("0.2")},
    ]
    variances = analyze_line_items(items)
    assert sum(v.current_cents for v in variances) == 30


@pytest.mark.parametrize(
    "lines",
    [
        [{"account_code": "01-100", "prior_year_cents": 100_010, "proposed_cents": 99_999}],
        [{"account_code": "01-100", "prior_year_amount": 1000.10, "proposed_amount": 999.99}],
    ],
    ids=["new-cents", "old-float"],
)
def test_get_revision_sends_exact_decimal_amounts(monkeypatch, lines):
    sent = []
    real = draft_budget_narrative
    revision = {
        "id": "00000000-0000-0000-0000-000000000001",
        "fiscal_year": 2027,
        "lines": lines,
    }

    async def fake_readback(session, revision_id):
        return revision

    def capture(department, priorities, items):
        sent.extend(items)
        return real(department, priorities, items)

    monkeypatch.setattr(budget_staff, "_readback", fake_readback)
    monkeypatch.setattr(budget_staff, "draft_budget_narrative", capture)

    asyncio.run(budget_staff.get_revision(revision["id"], session=object(), actor=None))

    assert sent == [
        {
            "account": "01-100",
            "prior_amount": Decimal("1000.10"),
            "current_amount": Decimal("999.99"),
        }
    ]
    assert all(not isinstance(item["prior_amount"], float) for item in sent)
    assert all(not isinstance(item["current_amount"], float) for item in sent)


def test_budget_sources_have_no_float_money_math():
    offenders = []
    for name in MONEY_FILES:
        text = (RUNTIME_DIR / name).read_text(encoding="utf-8")
        if "float(" in text:
            offenders.append(name)
    assert offenders == []
