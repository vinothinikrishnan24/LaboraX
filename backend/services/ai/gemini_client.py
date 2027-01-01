"""Optional Google Gemini REST client using Python stdlib urllib (zero extra deps).

Falls back cleanly to backend.services.ai.engine whenever GEMINI_API_KEY is unset,
AI_PROVIDER=demo, or Gemini times out / returns an error.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Any

from backend.config import get_settings

SYSTEM_INSTRUCTION = (
    "You are LaboraX AI, a concise, accurate scientific laboratory assistant. "
    "Never invent or guess molecular weights, CAS numbers, or safety ratings — "
    "tell users to verify against the reagent bottle SDS and LaboraX's deterministic calculators. "
    "Keep responses practical, clear, and plain-text (no raw HTML)."
)


def call_gemini_text(prompt: str, history: list[dict[str, str]] | None = None) -> tuple[str | None, str | None]:
    """Call Gemini generateContent API. Returns (text, error_reason)."""
    cfg = get_settings()
    if cfg.effective_ai_mode != "gemini":
        return None, "demo_mode"

    model = cfg.gemini_model
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"

    contents: list[dict[str, Any]] = []
    if history:
        for msg in history[-8:]:
            role = "model" if msg.get("role") == "assistant" else "user"
            txt = str(msg.get("content") or "").strip()
            if txt:
                contents.append({"role": role, "parts": [{"text": txt[:1500]}]})
    contents.append({"role": "user", "parts": [{"text": prompt[:2000]}]})

    body = json.dumps(
        {
            "system_instruction": {"parts": [{"text": SYSTEM_INSTRUCTION}]},
            "contents": contents,
            "generationConfig": {"temperature": 0.3, "maxOutputTokens": 700},
        }
    ).encode("utf-8")

    # Key is sent in the header (never URL query string) so it cannot leak into logs.
    req = urllib.request.Request(
        url,
        data=body,
        method="POST",
        headers={
            "Content-Type": "application/json",
            "x-goog-api-key": cfg.gemini_api_key,
        },
    )

    try:
        with urllib.request.urlopen(req, timeout=cfg.ai_timeout_seconds) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        candidates = payload.get("candidates") or []
        if not candidates:
            return None, "empty_candidates"
        parts = ((candidates[0].get("content") or {}).get("parts")) or []
        text = "".join(str(p.get("text") or "") for p in parts).strip()
        if not text:
            return None, "empty_text"
        return text, None
    except urllib.error.HTTPError as exc:
        return None, f"http_{exc.code}"
    except Exception:
        return None, "network_error"
