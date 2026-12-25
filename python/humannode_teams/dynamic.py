"""Opt-in questions, restricted to the host's single group and synthetic data."""
import base64
import hashlib
import json
import re
import sqlite3

from . import POLICY, ReviewError


def image_bytes(encoded):
    if not isinstance(encoded, str) or not 1 <= len(encoded) <= 1398104:
        raise ReviewError("INVALID_IMAGE")
    try:
        raw = base64.b64decode(encoded, validate=True)
    except ValueError:
        raise ReviewError("INVALID_IMAGE") from None
    if len(raw) > 1048576 or base64.b64encode(raw).decode() != encoded:
        raise ReviewError("INVALID_IMAGE")
    # Full decoding, dimensions, animation and metadata cleanup remain server-side.
    if not (raw.startswith(b"\x89PNG\r\n\x1a\n") or raw.startswith(b"\xff\xd8\xff")):
        raise ReviewError("INVALID_IMAGE")
    return raw


def assets(path):
    if not path:
        return {}
    with open(path, encoding="utf-8") as file:
        entries = json.load(file)
    if not isinstance(entries, dict):
        raise ValueError("Invalid image manifest")
    for name, encoded in entries.items():
        if not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", name):
            raise ValueError("Invalid image alias")
        image_bytes(encoded)
    return entries


def prepare(question, options, policy, image_base64, image_id, images, confirm):
    def valid(s, limit):
        return (
            isinstance(s, str)
            and 0 < len(s) <= limit
            and s.strip() == s
            and s.isprintable()
        )

    if not confirm:
        raise ReviewError("CONFIRM_REQUIRED")
    if not valid(question, 512):
        raise ReviewError("INVALID_QUESTION")
    if policy not in POLICY:
        raise ReviewError("INVALID_POLICY")
    body = dict(question=question, policy=policy)
    if options is not None:
        if not (
            2 <= len(options) <= 10
            and all(valid(o, 100) for o in options)
            and len(set(options)) == len(options)
        ):
            raise ReviewError("INVALID_OPTIONS")
        body["options"] = options
    if image_id is not None:
        if image_base64 is not None or image_id not in images:
            raise ReviewError("INVALID_IMAGE_REFERENCE")
        image_base64 = images[image_id]
    if image_base64 is not None:
        image_bytes(image_base64)
        body["attachment"] = image_base64
    return body


def scope(group):
    if not group:
        raise ReviewError("WRONG_GROUP")
    return hashlib.sha256(group.encode()).hexdigest()


def lookup(db, case_id, group):
    with sqlite3.connect(db) as conn:
        row = conn.execute(
            "SELECT scope,policy,work FROM dynamic_cases JOIN cases USING(id) WHERE id=?",
            (case_id,),
        ).fetchone()
    if not row:
        return None
    if row[0] != scope(group):
        raise ReviewError("WRONG_GROUP")
    if not row[2]:
        raise ReviewError("SUBMISSION_UNCERTAIN")
    return row[2], row[1]
