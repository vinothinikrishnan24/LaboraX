"""Read-only loader for database/seed_chemicals.json."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from backend.config import SEED_CHEMICALS_PATH


def load_seed_chemicals(path: Path | None = None) -> list[dict[str, Any]]:
    """Load verified laboratory chemical seed entries from JSON."""
    target = path or SEED_CHEMICALS_PATH
    if not target.exists():
        return []
    with target.open("r", encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, list):
        raise ValueError("Seed chemicals file must contain a JSON array.")
    return data
