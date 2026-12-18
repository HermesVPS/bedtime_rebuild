"""Prompt pack — segment the written book into illustrated scenes and write the
image + image-to-video prompt for each (phase 6).

The chapter prose is NOT rewritten here. Each chapter is split deterministically
into a few scene-sized chunks (paragraph groups, verbatim text), then one LLM
call per chapter names each scene (a <=40-char reading caption) and writes its
`image_prompt` (naming characters and places from the bibles so illustrations
stay on-model) and `image_to_video_prompt` (gentle motion for the video phase).

Splitting locally is deliberate: asking a reasoning model to quote a chapter
back verbatim is where it loops or silently edits the prose. Here the text is
guaranteed verbatim; the model only labels and prompts.
"""
import logging
import re

from . import llm
from .context import cast_names, cast_summary, setting_summary
from .models import PromptPack
from .parsing import clamp, loads_lenient

logger = logging.getLogger(__name__)

SYSTEM = (
    "You are a children's picture-book art director and editor. For each scene "
    "chunk of a bedtime story you write a short reading caption, a vivid "
    "illustration brief that keeps every character on-model, and a gentle "
    "camera-motion note for a slow animated still."
)

FALLBACK_MOTION = "A slow, gentle push-in with soft drifting light and subtle twinkling motion."
HEADING_LIMIT = 40
SCENE_KEYS = ("number", "chapter", "heading", "text", "image_prompt", "image_to_video_prompt")


def split_chapter(content, target_chars=800, max_scenes=4):
    """Split chapter prose into scene chunks deterministically (verbatim units).

    Paragraph groups (~target_chars each) are used when the chapter has
    paragraphs; a wall of text falls back to sentence groups. Chunk count is
    capped at `max_scenes`, merging chunks if the estimate overshoots.
    """
    text = (content or "").strip()
    if not text:
        return []

    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    sep = "\n\n"
    if len(paragraphs) == 1:
        paragraphs = [s.strip() for s in re.split(r"(?<=[.!?…\"'”’])\s+", paragraphs[0]) if s.strip()]
        sep = " "

    n = max(1, min(max_scenes, round(len(text) / target_chars) or 1))
    target = len(text) / n
    chunks, cur = [], ""
    for i, unit in enumerate(paragraphs):
        remaining_chunks = n - len(chunks)
        remaining_units = len(paragraphs) - i
        must_break = cur and remaining_units <= remaining_chunks - 1
        if cur and (must_break or len(cur) + len(sep) + len(unit) > target * 1.25):
            chunks.append(cur)
            cur = unit
        else:
            cur = f"{cur}{sep}{unit}" if cur else unit
    if cur:
        chunks.append(cur)
    while len(chunks) > n:
        chunks[-2:] = [chunks[-2] + sep + chunks[-1]]
    return chunks


def _build_chapter_prompt(dev, chapter, chunks):
    numbered = "\n\n".join(f"[SCENE {i}]\n{chunk}" for i, chunk in enumerate(chunks, 1))
    summary = next((e.get("summary", "") for e in (dev.plot_outline or [])
                    if e.get("chapter") == chapter.number), "")
    return (
        f"You are preparing the ILLUSTRATED SCENES for one chapter of the children's "
        f"bedtime book '{dev.concept.title}'.\n\n"
        f"BOOK CONCEPT: {dev.concept.logline}\n"
        f"AGE GROUP: {dev.concept.brief.age_group}\n\n"
        f"CHARACTERS — every character drawn in an image prompt must match these looks, "
        f"and be named exactly:\n{cast_summary(dev)}\n\n"
        f"SETTINGS — places must match these looks:\n{setting_summary(dev)}\n\n"
        f"CHAPTER {chapter.number}: '{chapter.title}'\n"
        f"Outline summary: {summary}\n\n"
        f"The chapter text is split into {len(chunks)} scene(s) below. For EACH scene "
        f"(matched by its index) return:\n"
        f"- index: the scene number shown above\n"
        f"- heading: a short, warm reading caption of at most {HEADING_LIMIT} characters "
        f"(not the full chapter title; an evocative phrase for that moment)\n"
        f"- image_prompt: 2-4 sentences describing ONE illustration for this moment — which "
        f"named characters appear (use their exact names and put their fixed look into the "
        f"description), the place (consistent with the settings above), the action and "
        f"emotion, and the light/mood. Do NOT name the art style and do NOT mention "
        f"captions, borders or text in the image.\n"
        f"- image_to_video_prompt: one sentence of gentle animation for this still — slow "
        f"camera move plus 1-2 subtle motions (e.g. fireflies drifting, fur ruffling, stars "
        f"twinkling). Nothing fast or jarring — it is a bedtime story.\n\n"
        f"SCENES:\n{numbered}\n\n"
        f"Return strict JSON only:\n"
        f'{{"scenes":[{{"index":1,"heading":"...","image_prompt":"...",'
        f'"image_to_video_prompt":"..."}}]}}'
    )


def _fallback_scene(chapter, index, chunk):
    """Usable prompts when the model reply is missing a scene: derived locally."""
    heading = chapter.title if index == 1 else f"{chapter.title} ({index})"
    return {
        "heading": clamp(heading, HEADING_LIMIT),
        "image_prompt": (
            f"An illustrated scene from '{chapter.title}': {clamp(chunk, 260, '…')}"
        ),
        "image_to_video_prompt": FALLBACK_MOTION,
    }


def _scene_meta(data):
    """Map index -> scene metadata from a parsed model reply (tolerant of 0/1-based)."""
    items = data.get("scenes") if isinstance(data, dict) else data
    if not isinstance(items, list):
        return {}
    meta = {}
    for pos, item in enumerate(items, 1):
        if not isinstance(item, dict):
            continue
        try:
            idx = int(item.get("index", pos))
        except (TypeError, ValueError):
            idx = pos
        # Accept 0-based indices from a model that counted from zero.
        if idx == 0:
            idx = 1
        meta[idx] = item
    return meta


def build_prompt_pack(dev, provider=None, model=None, target_chars=800, max_scenes=4,
                      force=False, max_tokens=2000, retries=2):
    """Segment every chapter of `dev` into scenes with image/motion prompts.

    Returns the PromptPack, or None if there are no chapters / nothing parsed.
    Skips when a pack already exists unless `force=True`.
    """
    chapters = [c for c in dev.chapters.all() if (c.content or "").strip()]
    if not chapters:
        logger.warning("build_prompt_pack: development %s has no written chapters", dev.id)
        return None

    existing = getattr(dev, "prompt_pack", None)
    if existing and existing.scenes and not force:
        logger.info("prompt pack already exists (%d scenes) — skipping (force=True to rebuild)",
                    len(existing.scenes))
        return existing

    logger.info("build_prompt_pack: '%s' — %d chapters, provider=%s",
                dev.concept.title, len(chapters), provider or "env-default")
    scenes = []
    for chapter in chapters:
        chunks = split_chapter(chapter.content, target_chars=target_chars, max_scenes=max_scenes)
        prompt = _build_chapter_prompt(dev, chapter, chunks)
        logger.info("  ch%s '%s' → %d scene chunk(s)", chapter.number, chapter.title, len(chunks))
        logger.debug("prompt (first 300 chars): %s", prompt[:300])

        raw = ""
        for attempt in range(1, retries + 1):
            raw = llm.chat(prompt, provider=provider, model=model, system=SYSTEM,
                           json_mode=True, max_tokens=max_tokens, task="prompt-pack") or ""
            if raw.strip():
                break
            logger.warning("chapter %s prompt-pack attempt %d/%d returned empty content",
                           chapter.number, attempt, retries)
        meta = _scene_meta(loads_lenient(raw))

        for idx, chunk in enumerate(chunks, 1):
            got = meta.get(idx, {})
            fallback = _fallback_scene(chapter, idx, chunk)
            heading = clamp(got.get("heading") or fallback["heading"], HEADING_LIMIT)
            image_prompt = (got.get("image_prompt") or "").strip() or fallback["image_prompt"]
            motion = (got.get("image_to_video_prompt") or "").strip() or fallback["image_to_video_prompt"]
            scenes.append({
                "number": len(scenes) + 1,
                "chapter": chapter.number,
                "heading": heading,
                "text": chunk,
                "image_prompt": image_prompt,
                "image_to_video_prompt": motion,
            })
        if not meta:
            logger.warning("chapter %s: no scene metadata parsed — used local fallbacks", chapter.number)

    if not scenes:
        logger.error("prompt pack failed: no scenes produced")
        return None

    pack, _ = PromptPack.objects.update_or_create(
        development=dev,
        defaults={
            "scenes": scenes,
            "provider": provider or "",
            "model": model or "",
        },
    )
    logger.info("prompt pack built: %d scenes across %d chapters (cast: %s)",
                len(scenes), len(chapters), cast_names(dev))
    return pack
