"""Validated request bodies for the Safety D20 staff API."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

_Positive = Annotated[int, Field(strict=True, gt=0)]
_Hex64 = Annotated[str, Field(min_length=64, max_length=64, pattern=r"^[0-9a-f]{64}$")]
_Kind = Literal["public_information", "training_record", "aggregate_statistics"]


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SafetyStatistic(_Model):
    label: str = Field(min_length=1, max_length=200)
    count: Annotated[int, Field(strict=True, ge=0)]


class SafetyCreate(_Model):
    kind: _Kind
    topic: str | None = Field(default=None, max_length=200)
    facts: list[str] | None = None
    staff_id: str | None = Field(default=None, max_length=128)
    topics: list[str] | None = None
    statistics: list[SafetyStatistic] | None = None
    internal_notes: str | None = Field(default=None, max_length=5000)


class SafetyEdit(_Model):
    expected_revision: _Positive
    topic: str | None = Field(default=None, max_length=200)
    facts: list[str] | None = None
    staff_id: str | None = Field(default=None, max_length=128)
    topics: list[str] | None = None
    statistics: list[SafetyStatistic] | None = None
    internal_notes: str | None = Field(default=None, max_length=5000)


class SafetyApproval(_Model):
    expected_revision: _Positive
    expected_sha256: _Hex64
    confirm: Literal[True]


class SafetyPublish(_Model):
    expected_revision: _Positive
    expected_sha256: _Hex64
    confirm: Literal[True]
    target_kind: str = Field(default="public_release", min_length=1, max_length=40)
    target_id: str | None = Field(default=None, max_length=200)


class SafetyRetraction(_Model):
    revision: _Positive
    reason: str = Field(min_length=1, max_length=1000)


__all__ = [
    "SafetyApproval",
    "SafetyCreate",
    "SafetyEdit",
    "SafetyPublish",
    "SafetyRetraction",
    "SafetyStatistic",
]
