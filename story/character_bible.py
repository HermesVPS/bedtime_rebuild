"""Character bible — expand the development cast into canonical illustrated
profiles (phase 4).

`StoryDevelopment.characters` is the sketch (name, role, appearance...). This
phase turns each into the story-object contract the illustration and narration
phases consume: `visual_description` (fixed look, used in every scene prompt),
`personality`, `voice_style` (for casting narration), `continuity_notes` (the
details that must not drift between scenes) and `image_prompt` (the canonical
reference portrait, style-prefixed, that every scene generation is conditioned
on).

Expansion is LLM-driven; the merge is local and defensive — the original cast
list and its names/roles stay authoritative, so a partial or messy model reply
degrades to a usable bible instead of losing a character.
"""
import logging

from . import llm
from .models import CharacterBible, StoryDevelopment
from .parsing import loads_lenient
from .style import styled

logger = logging.getLogger(__name__)

SYSTEM = (
    "You are a children's picture-book art director and story-bible editor. "
    "You write precise, consistent visual descriptions that illustrators can "
    "follow across many pages, and you write image prompts for a warm, cozy "
    "bedtime storybook."
)

CONTRACT = ("visual_description", "personality", "voice_style", "continuity_notes", "image_prompt")


def _fmt_cast(dev):
    lines = []
    for c in dev.characters or []:
        lines.append(
            f"- {c.get('name', '?')} ({c.get('role', '?')}, age {c.get('age', '?')}): "
            f"appearance: {c.get('appearance', '')}; personality: {c.get('personality', '')}; "
            f"motivation: {c.get('motivation', '')}"
        )
    return "\n".join(lines)


def _build_prompt(dev):
    brief = dev.concept.brief
    return (
        f"Build the CHARACTER BIBLE for a children's bedtime book.\n\n"
        f"TITLE: {dev.concept.title}\n"
        f"CONCEPT: {dev.concept.logline}\n"
        f"AGE GROUP: {brief.age_group}\n"
        f"GENRE: {brief.genre}   MOOD: {brief.mood}\n"
        f"THEMES: {', '.join(dev.themes or [])}\n\n"
        f"CAST TO EXPAND (keep every name, role and age exactly as given):\n{_fmt_cast(dev)}\n\n"
        f"For EACH character return an object with these fields:\n"
        f"- name (exactly as given)\n"
        f"- role\n"
        f"- age\n"
        f"- visual_description: one rich, concrete paragraph of what they look like — "
        f"species/body, hair/fur, eyes, clothing, colours, any signature item. Written so "
        f"two illustrators would draw the same character.\n"
        f"- personality: 1-2 sentences.\n"
        f"- voice_style: how their voice sounds when read aloud at bedtime (pitch, pace, warmth). "
        f"If the character does not speak, say so and describe their sounds.\n"
        f"- continuity_notes: the 3-5 fixed visual details that must never change between scenes.\n"
        f"- image_prompt: a canonical character reference portrait brief: the character, "
        f"plain simple background, friendly expression, showing the signature details. "
        f"Do NOT include any art-style words (the style is added separately) — describe "
        f"only the subject and scene.\n\n"
        f"Return strict JSON only:\n"
        f'{{"characters":[{{"name":"...","role":"...","age":"...",'
        f'"visual_description":"...","personality":"...","voice_style":"...",'
        f'"continuity_notes":"...","image_prompt":"..."}}]}}'
    )


def _merge(source_characters, llm_characters):
    """Match model output back onto the original cast by name; fill gaps from the sketch."""
    by_name = {}
    for item in llm_characters or []:
        if isinstance(item, dict) and item.get("name"):
            by_name[item["name"].strip().lower()] = item

    merged = []
    for src in source_characters or []:
        name = (src.get("name") or "").strip()
        got = by_name.get(name.lower(), {})
        visual = (got.get("visual_description") or src.get("appearance") or "").strip()
        image_prompt = (got.get("image_prompt") or "").strip() or (
            f"A canonical character reference portrait of {name}: {visual}"
        )
        merged.append({
            "name": name,
            "role": src.get("role", got.get("role", "")),
            "age": src.get("age", got.get("age", "")),
            "visual_description": visual,
            "personality": (got.get("personality") or src.get("personality") or "").strip(),
            "voice_style": (got.get("voice_style") or "").strip(),
            "continuity_notes": (got.get("continuity_notes") or "").strip(),
            "image_prompt": styled(image_prompt),
        })
    return merged


def build_character_bible(dev, provider=None, model=None, max_tokens=4000, retries=2):
    """Expand `dev.characters` into a CharacterBible. Returns it, or None on failure."""
    if not dev.characters:
        logger.warning("build_character_bible: development %s has no characters", dev.id)
        return None
    prompt = _build_prompt(dev)
    logger.info("build_character_bible: '%s' — %d characters, provider=%s",
                dev.concept.title, len(dev.characters), provider or "env-default")
    logger.debug("prompt (first 300 chars): %s", prompt[:300])

    raw = ""
    for attempt in range(1, retries + 1):
        raw = llm.chat(prompt, provider=provider, model=model, system=SYSTEM,
                       json_mode=True, max_tokens=max_tokens, task="character-bible") or ""
        if raw.strip():
            break
        logger.warning("character bible attempt %d/%d returned empty content", attempt, retries)

    data = loads_lenient(raw, expect="object")
    if not data or not isinstance(data.get("characters"), list):
        logger.error("character bible failed: unparseable response")
        return None

    characters = _merge(dev.characters, data["characters"])
    bible, _ = CharacterBible.objects.update_or_create(
        development=dev,
        defaults={
            "characters": characters,
            "provider": provider or "",
            "model": model or "",
        },
    )
    missing = [c["name"] for c in characters if not c.get("voice_style") or not c.get("continuity_notes")]
    logger.info("character bible built: %d characters (incomplete: %s)",
                len(characters), missing or "none")
    return bible
