from __future__ import annotations

import hashlib
import json
from typing import Any


def stable_row_hash(payload: dict[str, Any]) -> str:
    """
    Stable hash for idempotent ingestion.

    - Sort keys
    - Normalize to JSON
    - SHA256 hex
    """
    blob = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(blob).hexdigest()

