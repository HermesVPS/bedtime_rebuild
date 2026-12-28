"""Shared JSON extraction for model replies.

Models wrap JSON in prose or code fences often enough that `json.loads` alone
is not enough; every structured phase uses the same lenient fallback here.
`complete_json` wraps the whole "ask for JSON and cope with the model" loop:
reasoning models can return empty content (budget spent on chain-of-thought) or
a JSON reply cut off mid-string when the task is verbose — both are retried.
"""
import json
import logging
import re

logger = logging.getLogger(__name__)

TERSE_HINT = (
    "\n\nIMPORTANT: your previous reply was cut off or was not valid JSON. Return "
    "COMPLETE, valid JSON this time and keep every field short (one or two "
    "concise sentences per field)."
)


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


def complete_json(prompt, *, system, expect="object", json_mode=True, max_tokens=4000,
                  retries=2, task="", provider=None, model=None):
    """Ask the model for JSON and return `(data, raw_text)`.

    Attempt 1 sends the prompt as-is. Later attempts append TERSE_HINT so a
    truncated or unparseable reply is retried with shorter fields. `data` is
    None only when every attempt returned empty or unusable output.
    """
    from . import llm

    raw = ""
    label = task or "json call"
    for attempt in range(1, retries + 1):
        ask = prompt if attempt == 1 else prompt + TERSE_HINT
        raw = llm.chat(ask, provider=provider, model=model, system=system,
                       json_mode=json_mode, max_tokens=max_tokens, task=task) or ""
        if not raw.strip():
            logger.warning("%s attempt %d/%d returned empty content", label, attempt, retries)
            continue
        data = loads_lenient(raw, expect=expect)
        if data is not None:
            return data, raw
        logger.warning("%s attempt %d/%d returned truncated/unparseable JSON (%d chars)",
                       label, attempt, retries, len(raw))
    return None, raw


def clamp(text, limit, ellipsis=""):
    """Trim `text` to at most `limit` chars, preferring a word boundary."""
    text = (text or "").strip()
    if len(text) <= limit:
        return text
    cut = text[: limit - len(ellipsis)].rstrip()
    if " " in cut:
        cut = cut.rsplit(" ", 1)[0].rstrip(" ,;:.-")
    return cut + ellipsis
