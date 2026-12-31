from __future__ import annotations
import json
from typing import Any

def to_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',',':'))

def from_json(text: str) -> Any:
    return json.loads(text)
