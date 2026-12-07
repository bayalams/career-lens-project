import hashlib
import json


def calculate_payload_hash(payload: dict) -> str:

    serialized_payload = json.dumps(
        payload,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":")
    )

    return hashlib.sha256(
        serialized_payload.encode("utf-8")
    ).hexdigest()