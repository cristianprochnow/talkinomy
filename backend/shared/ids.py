"""ULID de 26 caracteres (Crockford base32) sem dependência externa."""

from __future__ import annotations

import os
import re
import time

ENCODING = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"
ULID_RE = re.compile(r"^[0-9A-HJKMNP-TV-Z]{26}$")


def new_ulid() -> str:
    timestamp = int(time.time() * 1000) & ((1 << 48) - 1)
    randomness = int.from_bytes(os.urandom(10), "big")
    value = (timestamp << 80) | randomness
    chars: list[str] = []
    for _ in range(26):
        chars.append(ENCODING[value & 31])
        value >>= 5
    return "".join(reversed(chars))


def is_ulid(value: str) -> bool:
    return bool(ULID_RE.fullmatch(value))
