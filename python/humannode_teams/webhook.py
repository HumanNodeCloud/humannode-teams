"""Verify the original bytes before parsing. Headers are case-insensitive."""

import hmac, json, time, uuid


def verify(raw, headers, secret):
    h = {k.lower(): v for k, v in headers.items()}
    ts = h.get("x-hn-timestamp", "")
    if (
        not secret
        or not ts.isascii()
        or not ts.isdecimal()
        or len(ts) > 12
        or abs(time.time() - int(ts)) > 300
    ):
        raise ValueError("timestamp or secret")
    expected = (
        "v1=" + hmac.digest(secret.encode(), ts.encode() + b"." + raw, "sha256").hex()
    )
    if not hmac.compare_digest(expected.encode(), h.get("x-hn-signature", "").encode()):
        raise ValueError("signature")
    data = json.loads(raw)
    if (
        not isinstance(data, dict)
        or str(uuid.UUID(str(data.get("id")))) != h.get("x-hn-event")
        or data["id"] != h["x-hn-event"]
    ):
        raise ValueError("event")
    if data.get("type") == "webhook.challenge":
        if not isinstance(data.get("nonce"), str) or not data["nonce"]:
            raise ValueError("nonce")
        return data, {
            "X-HN-Proof": hmac.digest(
                secret.encode(), data["nonce"].encode(), "sha256"
            ).hex()
        }
    if data.get("type") != "webhook.test" and not str(data.get("type")).startswith(
        "teams."
    ):
        raise ValueError("event type")
    return data, {}
