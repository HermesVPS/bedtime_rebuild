"""Shared JSON extraction for model replies.

Models wrap JSON in prose or code fences often enough that `json.loads` alone
is not enough; every structured phase uses the same lenient fallback here.
"""
import json
import re


def loads_lenient(raw, expect=None):
    """Parse a JSON value from an LLM reply.

    Tries a straight parse first, then the outermost {...} or [...] block.
    `expect` ("object" or "array") narrows which shape is acceptable.
    Returns the parsed value, or None if nothing usable was found.
    """
    if not raw:
        return None
    candidates = [raw.strip()]
    for m in re.finditer(r"```(?:json)?\s*(.*?)```", raw, flags=re.S):
        candidates.insert(0, m.group(1).strip())

    for text in candidates:
        try:
            value = json.loads(text)
        except Exception:
            continue
        if _shape_ok(value, expect):
            return value

    # Fall back to the outermost object/array embedded in prose.
    for pattern in (r"\{.*\}", r"\[.*\]"):
        m = re.search(pattern, raw, flags=re.S)
        if not m:
            continue
        try:
            value = json.loads(m.group(0))
        except Exception:
            continue
        if _shape_ok(value, expect):
            return value
    return None


def _shape_ok(value, expect):
    if expect == "object":
        return isinstance(value, dict)
    if expect == "array":
        return isinstance(value, list)
    return isinstance(value, (dict, list))


def clamp(text, limit, ellipsis=""):
    """Trim `text` to at most `limit` chars, preferring a word boundary."""
    text = (text or "").strip()
    if len(text) <= limit:
        return text
    cut = text[: limit - len(ellipsis)].rstrip()
    if " " in cut:
        cut = cut.rsplit(" ", 1)[0].rstrip(" ,;:.-")
    return cut + ellipsis
