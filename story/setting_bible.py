"""Setting bible — expand the development's places into canonical illustrated
profiles plus the single story-world setting (phase 5).

`StoryDevelopment.settings` is the sketch (name, description, mood). This phase
produces the story-object contract: each place gets a `visual_description`
(what it looks like, fixed for every scene drawn there) and a style-prefixed
`image_prompt` reference plate, and the book gets ONE consolidated `setting`
{"description", "image_prompt"} used as the cover/world image and as the
scenes' setting context.

Same defensive merge as the character bible: the original place list and names
stay authoritative, so a partial model reply still yields a usable bible.
"""
import logging

from . import llm
from .models import SettingBible
from .parsing import loads_lenient
from .style import styled

logger = logging.getLogger(__name__)

SYSTEM = (
    "You are a children's picture-book art director and story-bible editor. "
    "You write precise, consistent visual descriptions of places that "
    "illustrators can follow across many pages, and warm bedtime image prompts."
)


def _fmt_settings(dev):
    return "\n".join(
        f"- {s.get('name', '?')} (mood: {s.get('mood', '?')}): {s.get('description', '')}"
        for s in dev.settings or []
    )


def _build_prompt(dev):
    brief = dev.concept.brief
    return (
        f"Build the SETTING BIBLE for a children's bedtime book.\n\n"
        f"TITLE: {dev.concept.title}\n"
        f"CONCEPT: {dev.concept.logline}\n"
        f"AGE GROUP: {brief.age_group}\n"
        f"GENRE: {brief.genre}   MOOD: {brief.mood}\n"
        f"THEMES: {', '.join(dev.themes or [])}\n\n"
        f"PLACES TO EXPAND (keep every name exactly as given):\n{_fmt_settings(dev)}\n\n"
        f"Return TWO things as strict JSON:\n"
        f"1. settings — one object per place above, with: name (exactly as given), "
        f"description (sights, sounds, smells, mood, why it matters), mood, "
        f"visual_description (concrete visual layout: colours, light, key landmarks and "
        f"props, so two illustrators would paint the same place), image_prompt "
        f"(an establishing/background reference plate of this place with no main "
        f"characters in the foreground; do NOT include art-style words — the style is "
        f"added separately).\n"
        f"2. setting — ONE consolidated story-world object for the whole book: "
        f"description (1-3 sentences summarising the story's world and its signature "
        f"visual motif) and image_prompt (a wide establishing shot of that world; no "
        f"art-style words).\n\n"
        f"Return strict JSON only:\n"
        f'{{"settings":[{{"name":"...","description":"...","mood":"...",'
        f'"visual_description":"...","image_prompt":"..."}}],'
        f'"setting":{{"description":"...","image_prompt":"..."}}}}'
    )


def _merge(source_settings, llm_settings, llm_setting):
    by_name = {}
    for item in llm_settings or []:
        if isinstance(item, dict) and item.get("name"):
            by_name[item["name"].strip().lower()] = item

    merged = []
    for src in source_settings or []:
        name = (src.get("name") or "").strip()
        got = by_name.get(name.lower(), {})
        description = (got.get("description") or src.get("description") or "").strip()
        visual = (got.get("visual_description") or "").strip() or description
        image_prompt = (got.get("image_prompt") or "").strip() or (
            f"An establishing reference plate of {name}: {visual}"
        )
        merged.append({
            "name": name,
            "description": description,
            "mood": (got.get("mood") or src.get("mood") or "").strip(),
            "visual_description": visual,
            "image_prompt": styled(image_prompt),
        })

    setting = llm_setting if isinstance(llm_setting, dict) else {}
    world_description = (setting.get("description") or "").strip()
    if not world_description:
        world_description = " ".join(s["description"] for s in merged if s["description"])
    world_prompt = (setting.get("image_prompt") or "").strip() or (
        "A wide establishing shot of the story world: "
        + (merged[0]["visual_description"] if merged else world_description)
    )
    return merged, {"description": world_description, "image_prompt": styled(world_prompt)}


def build_setting_bible(dev, provider=None, model=None, max_tokens=4000, retries=2):
    """Expand `dev.settings` into a SettingBible. Returns it, or None on failure."""
    if not dev.settings:
        logger.warning("build_setting_bible: development %s has no settings", dev.id)
        return None
    prompt = _build_prompt(dev)
    logger.info("build_setting_bible: '%s' — %d places, provider=%s",
                dev.concept.title, len(dev.settings), provider or "env-default")
    logger.debug("prompt (first 300 chars): %s", prompt[:300])

    raw = ""
    for attempt in range(1, retries + 1):
        raw = llm.chat(prompt, provider=provider, model=model, system=SYSTEM,
                       json_mode=True, max_tokens=max_tokens, task="setting-bible") or ""
        if raw.strip():
            break
        logger.warning("setting bible attempt %d/%d returned empty content", attempt, retries)

    data = loads_lenient(raw, expect="object")
    if not data or not isinstance(data.get("settings"), list):
        logger.error("setting bible failed: unparseable response")
        return None

    settings, setting = _merge(dev.settings, data["settings"], data.get("setting"))
    bible, _ = SettingBible.objects.update_or_create(
        development=dev,
        defaults={
            "settings": settings,
            "setting": setting,
            "provider": provider or "",
            "model": model or "",
        },
    )
    logger.info("setting bible built: %d places, world setting %d chars",
                len(settings), len(setting.get("description", "")))
    return bible
