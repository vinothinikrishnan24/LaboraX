"""Pydantic v2 schemas for /api/ai/* endpoints with strict length and safety limits."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class AiStatusResponse(BaseModel):
    mode: Literal["demo", "gemini"]
    model: str
    provider_setting: str
    gemini_configured: bool
    rate_limit_per_min: int
    privacy_note: str


class AiParseRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=1000)


class AiChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(..., min_length=1, max_length=2000)


class AiChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000)
    history: list[AiChatMessage] = Field(default_factory=list, max_length=8)
    context: dict[str, Any] | None = None


class AiExplainReagentRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=180)
    formula: str = Field(default="", max_length=120)
    molecular_weight: float | None = Field(default=None, gt=0)
    n_factor: float | None = Field(default=None, gt=0)
    override_mw: float | None = Field(default=None, gt=0)
    override_n_factor: float | None = Field(default=None, gt=0)
    calc_type: str = Field(default="normality", max_length=32)


class AiProtocolRequest(BaseModel):
    calc_type: str = Field(..., min_length=1, max_length=32)
    chemical_name: str = Field(default="", max_length=180)
    formula_display: str = Field(default="", max_length=120)
    inputs: dict[str, Any] = Field(default_factory=dict)
    result: dict[str, Any] = Field(default_factory=dict)


class AiFormulaRequest(BaseModel):
    formula: str = Field(..., min_length=1, max_length=120)


class AiInsightsRequest(BaseModel):
    entries: list[dict[str, Any]] = Field(default_factory=list, max_length=100)
