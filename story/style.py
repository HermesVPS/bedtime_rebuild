"""Shared visual style for the illustration phases.

Every canonical character/setting image prompt starts with the same style
prefix so illustrations across a library (and across scenes of one book) look
like they belong to the same series. Scene prompts stay plain and get the
prefix applied at image-generation time via `styled()`.
"""

STYLE_PREFIX = (
    "Children's picture book illustration, warm cozy storybook style, soft dreamy "
    "lighting, gentle bedtime mood, rich but muted colours, textured brushwork."
)


def styled(prompt):
    """Prefix `prompt` with STYLE_PREFIX unless it already carries it."""
    prompt = (prompt or "").strip()
    if not prompt:
        return STYLE_PREFIX
    if prompt.lower().startswith(STYLE_PREFIX[:30].lower()):
        return prompt
    return f"{STYLE_PREFIX} {prompt}"
