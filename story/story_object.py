"""The story object — the canonical output contract of the engine.

A finished story is ONE JSON document: title, the character bible (contract
fields only), the consolidated setting, and the illustrated scenes. Downstream
renderers (storyboard bridge, image/video/bundle phases) consume only this, so
content stays decoupled from presentation: one story object, many render
targets.
"""
import json
import logging
from pathlib import Path

logger = logging.getLogger(__name__)

CHARACTER_KEYS = ("name", "visual_description", "personality", "voice_style",
                  "continuity_notes", "image_prompt")
SCENE_KEYS = ("heading", "text", "image_prompt", "image_to_video_prompt")


def build_story_object(dev):
    """Assemble the contract dict from a development's built phases.

    Requires the character bible, setting bible and prompt pack. Raises
    ValueError naming exactly which phases are missing.
    """
    bible = getattr(dev, "character_bible", None)
    setting_bible = getattr(dev, "setting_bible", None)
    pack = getattr(dev, "prompt_pack", None)

    missing = []
    if not bible or not bible.characters:
        missing.append("character bible (phase 4)")
    if not setting_bible or not setting_bible.settings:
        missing.append("setting bible (phase 5)")
    if not pack or not pack.scenes:
        missing.append("prompt pack (phase 6)")
    if missing:
        raise ValueError("cannot build story object — missing: " + ", ".join(missing))

    obj = {
        "title": dev.concept.title,
        "characters": [{k: c.get(k, "") for k in CHARACTER_KEYS} for c in bible.characters],
        "setting": {
            "description": setting_bible.setting.get("description", ""),
            "image_prompt": setting_bible.setting.get("image_prompt", ""),
        },
        "scenes": [{k: s.get(k, "") for k in SCENE_KEYS} for s in pack.scenes],
    }
    logger.info("story object assembled: '%s' — %d characters, %d scenes",
                obj["title"], len(obj["characters"]), len(obj["scenes"]))
    return obj


def write_story_object(dev, path):
    """Build the story object for `dev` and write it to `path` (UTF-8 JSON)."""
    obj = build_story_object(dev)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    logger.info("story object written to %s (%d bytes)", path, path.stat().st_size)
    return obj
