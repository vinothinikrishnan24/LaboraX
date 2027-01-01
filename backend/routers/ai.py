"""FastAPI router for LaboraX dual-mode AI Lab Assistant endpoints (/api/ai/*)."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Request

from backend.config import get_settings
from backend.schemas.ai import (
    AiChatRequest,
    AiExplainReagentRequest,
    AiFormulaRequest,
    AiInsightsRequest,
    AiParseRequest,
    AiProtocolRequest,
    AiStatusResponse,
)
from backend.services.ai import engine, formula_parser, gemini_client
from backend.services.ai.rate_limit import check_rate_limit

router = APIRouter(prefix="/ai", tags=["ai"])


@router.get("/status", response_model=AiStatusResponse)
def get_ai_status() -> AiStatusResponse:
    """Report active AI mode and limits without ever exposing API keys."""
    cfg = get_settings()
    mode = cfg.effective_ai_mode
    return AiStatusResponse(
        mode=mode,  # type: ignore[arg-type]
        model=cfg.gemini_model if mode == "gemini" else engine.DEMO_MODEL,
        provider_setting=cfg.ai_provider,
        gemini_configured=cfg.gemini_configured,
        rate_limit_per_min=cfg.ai_rate_limit_per_min,
        privacy_note="AI chat stays in your browser localStorage and is never saved to the shared database.",
    )


@router.post("/parse")
def parse_lab_problem(payload: AiParseRequest, request: Request) -> dict[str, Any]:
    """Parse a natural-language preparation/conversion prompt into deterministic math."""
    check_rate_limit(request)
    return engine.parse_problem(payload.query)


@router.post("/chat")
def ai_chat(payload: AiChatRequest, request: Request) -> dict[str, Any]:
    """Answer lab chemistry questions (Gemini when configured, built-in demo fallback)."""
    check_rate_limit(request)
    cfg = get_settings()
    base_result = engine.chat_reply(
        message=payload.message,
        history=[m.model_dump() for m in payload.history],
        context=payload.context,
    )

    # Always keep deterministic parsed calculations exact; only use Gemini for prose answers.
    if cfg.effective_ai_mode == "gemini" and not base_result.get("parsed_problem"):
        context_note = ""
        if payload.context:
            context_note = f"\n\nActive LaboraX context (trust these numbers): {payload.context}"
        gem_text, err = gemini_client.call_gemini_text(
            payload.message + context_note,
            history=[m.model_dump() for m in payload.history],
        )
        if gem_text:
            base_result["reply"] = gem_text
            base_result["mode"] = "gemini"
            base_result["model"] = cfg.gemini_model
            base_result["fallback_used"] = False
        else:
            base_result["fallback_used"] = True
            base_result["fallback_reason"] = err
    return base_result


@router.post("/explain-reagent")
def explain_reagent_endpoint(
    payload: AiExplainReagentRequest, request: Request
) -> dict[str, Any]:
    """Explain n-factor stoichiometry, override caveats, and SDS safety precautions."""
    check_rate_limit(request)
    return engine.explain_reagent(
        name=payload.name,
        formula=payload.formula,
        molecular_weight=payload.molecular_weight,
        n_factor=payload.n_factor,
        override_mw=payload.override_mw,
        override_n_factor=payload.override_n_factor,
        calc_type=payload.calc_type,
    )


@router.post("/protocol")
def generate_protocol_endpoint(
    payload: AiProtocolRequest, request: Request
) -> dict[str, Any]:
    """Generate a printable bench SOP directly from verified calculation output."""
    check_rate_limit(request)
    return engine.generate_protocol(
        calc_type=payload.calc_type,
        chemical_name=payload.chemical_name,
        formula_display=payload.formula_display,
        inputs=payload.inputs,
        result=payload.result,
    )


@router.post("/estimate-formula")
def estimate_formula_endpoint(
    payload: AiFormulaRequest, request: Request
) -> dict[str, Any]:
    """Deterministically parse a chemical formula into exact IUPAC MW and elements."""
    check_rate_limit(request)
    try:
        return formula_parser.parse_formula(payload.formula)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/insights")
def insights_endpoint(payload: AiInsightsRequest, request: Request) -> dict[str, Any]:
    """Analyze submitted calculation history rows for outliers and reusable templates."""
    check_rate_limit(request)
    return engine.generate_insights(payload.entries)
