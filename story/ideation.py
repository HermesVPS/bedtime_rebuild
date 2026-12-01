"""Ideation — generate story concepts with built-in repetition checks.

Phase 1 of the rebuild. The repetition guard has three layers:
  1. Prompt-side: recent history (title + one-line logline) is fed to the model
     as an explicit "do NOT repeat these ideas — even under a different name".
  2. Literal similarity: title word-overlap + shingle Jaccard catches
     near-verbatim repeats.
  3. Semantic similarity: embedding cosine-similarity catches "same idea,
     different name" repeats that surface under new titles.

Layers 1-2 are free; layer 3 uses cheap OpenAI embeddings and degrades
gracefully to 1-2 if no embedding key is available.
"""
import json
import logging
import math
import re

from . import llm
from .models import Concept

logger = logging.getLogger(__name__)

SYSTEM = (
    "You are a children's bedtime-story ideator. You invent original, emotionally "
    "resonant story concepts for a specific age group. You deliberately avoid "
    "clichés and never repeat an idea you have already seen, even in paraphrase."
)

LITERAL_THRESHOLD = 0.5     # title-overlap / shingle-Jaccard (near-verbatim)
SEMANTIC_THRESHOLD = 0.85   # embedding cosine similarity (same idea, new name)


def _norm(text):
    return re.sub(r"[^a-z0-9 ]+", " ", (text or "").lower())


def _words(text):
    return set(_norm(text).split())


def _shingles(text, k=3):
    w = _norm(text).split()
    return {" ".join(w[i:i + k]) for i in range(len(w) - k + 1)}


def _jaccard(a, b):
    A, B = _shingles(a), _shingles(b)
    return len(A & B) / len(A | B) if A and B else 0.0


def _title_overlap(a, b):
    A, B = _words(a), _words(b)
    return len(A & B) / len(A | B) if A and B else 0.0


def _literal(t1, l1, t2, l2):
    return max(_title_overlap(t1, t2), _jaccard(f"{t1} {l1}", f"{t2} {l2}"))


def _cosine(a, b):
    if not a or not b:
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(x * x for x in b))
    return dot / (na * nb) if na and nb else 0.0


def _embed(text):
    try:
        return llm.embed(text)
    except Exception:
        return None


def _build_prompt(brief, count, avoid):
    avoid = "\n".join(f"- {a}" for a in avoid)
    avoid_block = (
        f"\n\nConcepts already generated — do NOT repeat any of these IDEAS, even "
        f"under a different title, animal, or character name. A new name for the "
        f"same premise still counts as a repeat:\n{avoid}"
    ) if avoid else ""
    theme = "any theme of your choosing" if brief.topic.lower() == "surprise me" else f"theme: {brief.topic}"
    return (
        f"Generate {count} DISTINCT original bedtime-story concepts for children aged "
        f"{brief.age_group}. {theme}. Genre: {brief.genre}. Mood: {brief.mood}. "
        f"Each concept must be clearly different from every other one — no two about the "
        f"same animal, situation, or lesson.{avoid_block}\n\n"
        f'Return strict JSON only: {{"concepts":[{{"title":"...","logline":"one sentence"}}]}}'
    )


def _parse(raw):
    try:
        data = json.loads(raw)
        return [{"title": c["title"], "logline": c["logline"]} for c in data["concepts"]]
    except Exception:
        pass
    out = []
    for m in re.finditer(r'"title"\s*:\s*"([^"]+)"\s*,\s*"logline"\s*:\s*"([^"]+)"', raw):
        out.append({"title": m.group(1), "logline": m.group(2)})
    return out


def _dup(concept, emb, other, other_emb, literal_threshold, semantic_threshold):
    """Return (score, is_semantic) if `concept` duplicates `other`, else None."""
    lit = _literal(concept["title"], concept["logline"], other["title"], other["logline"])
    sem = _cosine(emb, other_emb) if (emb and other_emb) else 0.0
    if lit >= literal_threshold or sem >= semantic_threshold:
        return max(lit, sem), sem >= semantic_threshold
    return None


def generate_concepts(brief, count=10, provider=None, model=None,
                      literal_threshold=LITERAL_THRESHOLD, semantic_threshold=SEMANTIC_THRESHOLD):
    """Generate `count` concepts for a brief, flagging literal + semantic repeats."""
    logger.info("generate_concepts: brief='%s' count=%d provider=%s",
                brief.topic, count, provider or "env-default")
    history = list(Concept.objects.values("id", "title", "logline", "embedding"))
    logger.debug("history loaded: %d concepts (last 30 used in prompt)", len(history))
    avoid = [f"{h['title']} — {h['logline'][:140]}" for h in history[-30:]]
    prompt = _build_prompt(brief, count, avoid)
    logger.debug("prompt (first 300 chars): %s", prompt[:300])
    raw = llm.chat(prompt, provider=provider, model=model, system=SYSTEM, json_mode=True, task="ideation")
    parsed = _parse(raw)
    logger.info("parsed %d concepts from response", len(parsed))
    if not parsed:
        logger.warning("no concepts parsed — response likely not JSON")
        return []

    results = []
    for c in parsed:
        emb = _embed(f"{c['title']}. {c['logline']}")
        logger.debug("checking '%s' (embedding %s)", c["title"], "ok" if emb else "skipped")
        worst = None  # {"id", "title", "score", "semantic"}
        for h in history:
            r = _dup(c, emb, h, h.get("embedding"), literal_threshold, semantic_threshold)
            if r and (worst is None or r[0] > worst["score"]):
                worst = {"id": h["id"], "title": h["title"], "score": round(r[0], 3), "semantic": r[1]}
        for kept in results:
            r = _dup(c, emb, kept, kept.get("embedding"), literal_threshold, semantic_threshold)
            if r and (worst is None or r[0] > worst["score"]):
                worst = {"id": kept["id"], "title": kept["title"], "score": round(r[0], 3), "semantic": r[1]}

        if worst:
            logger.info("  '%s' → DUP of '%s' (score=%.3f, %s)",
                        c["title"], worst["title"], worst["score"],
                        "semantic" if worst["semantic"] else "literal")
        else:
            logger.debug("  '%s' → fresh", c["title"])

        obj = Concept.objects.create(
            brief=brief,
            title=c["title"],
            logline=c["logline"],
            duplicate_of_id=worst["id"] if worst else None,
            similarity=worst["score"] if worst else 0.0,
            embedding=emb,
        )
        results.append({
            "id": obj.id, "title": obj.title, "logline": obj.logline,
            "duplicate": bool(worst), "semantic": bool(worst and worst["semantic"]),
            "similarity": obj.similarity, "embedding": emb,
        })
    dups = sum(1 for r in results if r["duplicate"])
    logger.info("done: %d generated, %d flagged as repeats", len(results), dups)
    return results
