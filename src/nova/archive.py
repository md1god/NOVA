from __future__ import annotations
import hashlib, json

def digest_record(record: dict) -> str:
    b=json.dumps(record, sort_keys=True, separators=(',',':'), ensure_ascii=False).encode('utf-8')
    return hashlib.sha256(b).hexdigest()
