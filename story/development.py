"""Story development — turn a selected concept into characters, settings,
themes, and a chapter-by-chapter plot outline (phase 2).

This is the blueprint that later phases build on: the book-writing phase turns
the outline into prose, the character-bible phase expands `characters`, and the
image phase illustrates `settings` + key `plot_outline` beats.
"""
import json
import logging
import re

from . import llm
from .models import Concept, StoryDevelopment

logger = logging.getLogger(__name__)

SYSTEM = (
    "You are a children's literature development editor. You expand a story "
    "concept into rich, coherent, age-appropriate narrative elements for a "
    "children's bedtime book."
)


def _build_prompt(concept, chapters):
    return (
        f"Develop this story concept into the foundation of a children's bedtime book.\n\n"
        f"TITLE: {concept.title}\n"
        f"CONCEPT: {concept.logline}\n\n"
        f"Produce four sections:\n"
        f"1. characters — 3-5 named characters (protagonist, supporting cast, and any gentle "
        f"challenge/antagonist). For each: name, role, age, appearance, personality, motivation.\n"
        f"2. settings — 3-5 key places. For each: name, description (sights, sounds, smells, mood), "
        f"and why it matters to the plot.\n"
        f"3. themes — 3-5 life lessons or values woven naturally into the story.\n"
        f"4. plot_outline — a {chapters}-chapter outline. Each chapter: number, title, and a 2-3 "
        f"sentence summary that advances the story and ends with a hook into the next chapter.\n\n"
        f"Return strict JSON only:\n"
        f'{{"characters":[{{"name":"...","role":"...","age":"...","appearance":"...",'
        f'"personality":"...","motivation":"..."}}],'
        f'"settings":[{{"name":"...","description":"...","mood":"..."}}],'
        f'"themes":["...","..."],'
        f'"plot_outline":[{{"chapter":1,"title":"...","summary":"..."}}]}}'
    )


def _parse(raw):
    try:
        return json.loads(raw)
    except Exception:
        pass
    m = re.search(r"\{.*\}", raw, flags=re.S)
    if m:
        try:
            return json.loads(m.group(0))
        except Exception:
            pass
    return None


def develop_concept(concept, chapters=8, provider=None, model=None):
    """Develop `concept` into a StoryDevelopment record. Returns it, or None on failure."""
    logger.info("develop_concept: '%s' chapters=%d provider=%s",
                concept.title, chapters, provider or "env-default")
    prompt = _build_prompt(concept, chapters)
    logger.debug("prompt (first 300 chars): %s", prompt[:300])
    raw = llm.chat(prompt, provider=provider, model=model,
                   system=SYSTEM, json_mode=True, task="story-development")
    data = _parse(raw)
    if not data:
        logger.warning("could not parse development response")
        return None

    dev, _ = StoryDevelopment.objects.update_or_create(
        concept=concept,
        defaults={
            "characters": data.get("characters", []),
            "settings": data.get("settings", []),
            "themes": data.get("themes", []),
            "plot_outline": data.get("plot_outline", []),
            "provider": provider or "",
            "model": model or "",
        },
    )
    logger.info("developed: %d characters, %d settings, %d themes, %d chapters",
                len(dev.characters), len(dev.settings), len(dev.themes), len(dev.plot_outline))
    return dev
