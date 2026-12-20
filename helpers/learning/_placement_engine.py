"""Which placement engine a learner takes: the classic map test or the skills check (ADR 0018).

`SKILLS_CHECK_MODE` is the switch: `off` is a kill switch (everyone takes the classic test, whatever a
teacher chose), `opt_in` lets a teacher switch single learners, `on` makes the skills check the default.
In production the skills check also needs its audio: a reading test whose prompts cannot be heard
tests nothing, so below 90% of the item bank's voiced prompts and recorded clips present in the bucket
the classic test is served instead.
"""

import time
from dataclasses import dataclass
from typing import Literal

from extensions import db
from helpers.audio_cache import spoken_form
from helpers.eleven_labs import audio_filename
from helpers.storage import get_bucket
from models import Learner, SkillsCheckItem
from settings import get_settings

__all__ = ["READY_RATIO", "EngineDecision", "audio_ready_ratio", "engine_decision", "placement_engine_for"]

Engine = Literal["legacy", "skills_check"]
#: The share of the bank's spoken prompts and recorded clips that must exist before the check runs.
READY_RATIO = 0.9
#: The ratio is a bucket lookup per prompt, so a result is reused for this long.
_CACHE_SECONDS = 600
_cache: dict[str, tuple[float, float]] = {}


@dataclass(frozen=True)
class EngineDecision:
    """The engine to serve, and why the skills check was not served when it was wanted."""

    engine: Engine
    wanted: bool = False
    audio_ratio: float | None = None


def audio_ready_ratio(*, use_cache: bool = True) -> float:
    """Share (0 to 1) of the item bank's audio that exists in the bucket; 0 when the bank is empty."""
    cached = _cache.get("ratio")
    if use_cache and cached and time.monotonic() - cached[0] < _CACHE_SECONDS:
        return cached[1]
    prompts, clips = set(), set()
    for prompt, clip in db.session.execute(db.select(SkillsCheckItem.prompt, SkillsCheckItem.prompt_audio)):
        if spoken := spoken_form(prompt):
            prompts.add(spoken)
        if clip:
            clips.add(clip)
    keys = {"audio/" + audio_filename(text) for text in prompts} | {"content/audio/" + clip for clip in clips}
    if not db.session.scalar(db.select(db.func.count(SkillsCheckItem.id))):
        ratio = 0.0
    elif not keys:
        ratio = 1.0
    else:
        bucket = get_bucket()
        ratio = sum(1 for key in keys if bucket.exists(key)) / len(keys)
    _cache["ratio"] = (time.monotonic(), ratio)
    return ratio


def engine_decision(learner: Learner) -> EngineDecision:
    """The engine `learner` takes now.

    `off` always gives the classic test. Otherwise the learner's own choice, or the mode's default
    (`on`: skills check, `opt_in`: classic). A skills check that is wanted but whose audio is missing
    in production falls back to the classic test, with the ratio so the caller can report it.
    """
    settings = get_settings()
    mode = settings.skills_check_mode
    if mode == "off":
        return EngineDecision("legacy")
    chosen = learner.placement_engine
    wanted = chosen == "skills_check" or (chosen is None and mode == "on")
    if not wanted:
        return EngineDecision("legacy")
    if settings.is_production:
        ratio = audio_ready_ratio()
        if ratio < READY_RATIO:
            return EngineDecision("legacy", wanted=True, audio_ratio=ratio)
        return EngineDecision("skills_check", wanted=True, audio_ratio=ratio)
    return EngineDecision("skills_check", wanted=True)


def placement_engine_for(learner: Learner) -> Engine:
    """`"skills_check"` or `"legacy"`: which test `learner` takes on the map page and in the API."""
    return engine_decision(learner).engine
