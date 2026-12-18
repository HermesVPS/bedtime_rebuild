"""Shared cast/setting summaries for prompts across the later phases.

One place that decides how the cast and places are described to a model, so
book writing, bibles and the prompt pack all name characters identically. Later
phases prefer the richer `CharacterBible` descriptions when they exist.
"""
import logging

logger = logging.getLogger(__name__)


def cast_summary(dev):
    """One block describing the cast; uses the character bible when built."""
    bible = getattr(dev, "character_bible", None)
    if bible and bible.characters:
        return "\n".join(
            f"- {c.get('name', '?')} ({c.get('role', '?')}): "
            f"looks like: {c.get('visual_description', '')} — "
            f"personality: {c.get('personality', '')}"
            for c in bible.characters
        )
    return "\n".join(
        f"- {c.get('name', '?')} ({c.get('role', '?')}): "
        f"{c.get('personality', '')} — {c.get('appearance', '')}"
        for c in dev.characters or []
    )


def setting_summary(dev):
    """One block describing the places; uses the setting bible when built."""
    bible = getattr(dev, "setting_bible", None)
    if bible and bible.settings:
        return "\n".join(
            f"- {s.get('name', '?')}: {s.get('description', '')} "
            f"(looks like: {s.get('visual_description', '')})"
            for s in bible.settings
        )
    return "\n".join(
        f"- {s.get('name', '?')}: {s.get('description', '')}"
        for s in dev.settings or []
    )


def cast_names(dev):
    """Plain comma-separated list of character names (for prompt brevity)."""
    bible = getattr(dev, "character_bible", None)
    chars = bible.characters if bible and bible.characters else (dev.characters or [])
    return ", ".join(c.get("name", "?") for c in chars)
