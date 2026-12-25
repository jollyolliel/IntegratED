"""Pre-generated ElevenLabs audio, served by the hash of its words.

A question never stores an audio URL. Its clip is `/audio/<md5 of "text:voice">.mp3` (`audio_url`).
`serve` sends that file if it is in storage, and is a 404 otherwise: a request never calls
ElevenLabs, and no other voice stands in. A page is given the URLs of clips that exist (`Clips`) and
shows no speaker for the rest. A question whose `question_sound` is off has no audio at all.

What a button can read is decided here once, by `read_text` and `tapped_words`: the API answers with
those clips and the batch generates the same ones.

The files are made in one batch by `flask import-questions --sound` (`generate_spoken_audio`): every
text a button can read (`spoken_texts`), skipping files that already exist. Run it after each content
import, translation change or voice change; until then, new words have no speaker. `missing_clips`
(`flask check-audio`, and the end of every release) lists what has no file.

Text is voiced in its spoken form (`spoken_form`): markup dropped, a blank (`___`, `{input}`) said
as "blank".
"""

from __future__ import annotations

import html
import logging
import re
from typing import TYPE_CHECKING, NamedTuple

from flask import Response, abort

from extensions import db
from helpers import eleven_labs
from helpers.storage import AUDIO_PREFIX, get_bucket

if TYPE_CHECKING:
    from models import MapQuestion, Question

logger = logging.getLogger(__name__)

#: The batch stops after this many failures in a row: ElevenLabs is down or the key is wrong, and
#: each further text would only wait out its own timeout.
GIVE_UP_AFTER_FAILURES = 3

_FILENAME = re.compile(r"[0-9a-f]{32}\.mp3")

# `[^<>]` rather than `[^>]`: a run of unclosed `<` then costs linear time, not quadratic.
_TAG = re.compile(r"<[^<>]*>")
_BLANK = re.compile(r"_{2,}|\{input\}")
_SPACE = re.compile(r"\s+")
#: A text with no letter or digit, such as a picture answer, has nothing to say.
_WORD = re.compile(r"[^\W_]")
_SPACE_BEFORE_PUNCTUATION = re.compile(r" ([.,!?;:])")

#: Interface lines a game reads aloud (as well as its questions), voiced in every language.
SPOKEN_UI_KEYS = (
    "learner.match_up.instruction",
    "learner.potion_workshop.book_title_first",
    "learner.potion_workshop.book_title_next",
)

def spoken_form(text: str | None) -> str:
    """`text` as it is said: markup dropped, entities decoded, a blank said as "blank", spaces
    collapsed. Empty when there is nothing to say: no text, or only pictures or punctuation."""
    plain = html.unescape(_TAG.sub(" ", text or ""))
    # A dropped tag leaves a space, so `<b>box</b>.` reads "box ." until the space is closed up.
    spoken = _SPACE_BEFORE_PUNCTUATION.sub(r"\1", _SPACE.sub(" ", _BLANK.sub("blank", plain))).strip()
    return spoken if _WORD.search(spoken) else ""


def audio_url(text: str | None) -> str | None:
    """The URL the audio of `text` is served from, whether or not it exists yet; None when there is
    nothing to say."""
    spoken = spoken_form(text)
    return f"/audio/{eleven_labs.audio_filename(spoken)}" if spoken else None


class Clips:
    """The clips in storage, from one listing however many texts are asked about."""

    def __init__(self) -> None:
        self._names: set[str] | None = None
        try:
            self._names = get_bucket().names(AUDIO_PREFIX)
        except Exception:  # losing a non-reader's audio over one failed listing is worse than a 404
            logger.exception("Could not list the audio clips; offering them all")

    def url(self, text: str | None) -> str | None:
        """The URL of `text`'s clip; None when there is no clip or nothing to say."""
        url = audio_url(text)
        if url is None or (self._names is not None and url.rsplit("/", 1)[-1] not in self._names):
            return None
        return url


def has_audio(text: str | None) -> bool:
    """Whether the file behind `audio_url(text)` has been generated."""
    return Clips().url(text) is not None


def clip_url(text: str | None) -> str | None:
    """`audio_url(text)` when that file has been generated, else None: what a page's button plays."""
    return Clips().url(text)


def read_text(question: Question | MapQuestion) -> str | None:
    """What a question's own speaker reads: its text, or its prompt when it has none.

    None for Match Up, whose speaker reads the game's instruction.
    """
    if question.content_type == "match":
        return None
    return question.question_text if spoken_form(question.question_text) else question.question_prompt


def tapped_words(question: Question, game_type: str | None) -> list[str]:
    """The words of a lesson question that are said when tapped, in a lesson of `game_type`: a game's
    options, the chips of "tap each word", Match Up's items. The quiz never reads out its options."""
    from helpers.learning import GAMES

    words: list[object] = []
    if question.content_type == "vocabulary_audio":
        words += question.word_bank or []
    elif question.content_type == "match":
        words += [pair.get(side) for pair in question.match_pairs or [] for side in ("left", "right")]
    elif game_type in GAMES and GAMES[game_type].serves == "choices":
        words += question.options or []
    return [word for word in words if isinstance(word, str)]


class SpokenText(NamedTuple):
    """A text a button can read, in its spoken form, and where it is."""

    text: str
    where: str
    #: A question that is only heard: without its clip the learner has to read it.
    listening: bool = False


def _ui_lines() -> set[str]:
    """Each of `SPOKEN_UI_KEYS` in every language that has it."""
    from helpers.i18n import NATIVE_LANGS, _load_json, _resolve

    lines: set[str] = set()
    for lang in NATIVE_LANGS:
        tree = _load_json(lang)
        if tree:
            lines.update(line for key in SPOKEN_UI_KEYS if (line := _resolve(tree, key)))
    return lines


def _spoken() -> list[SpokenText]:
    """Every text a button can read, once each, the most needed first."""
    from models import Lesson, MapQuestion, Question, Subject, Topic
    from routes.base._public import LANDING_DEMO_QUESTIONS

    found: list[SpokenText] = []
    placement = db.session.execute(
        db.select(MapQuestion, Subject.name).join(MapQuestion.subject)
        .where(MapQuestion.question_sound.is_not(False)).order_by(MapQuestion.level, MapQuestion.id)
    ).all()
    for question, scale in sorted(placement, key=lambda row: not row[0].audio_only):
        where = f"Map Test > {scale} level {question.level}"
        found.append(SpokenText(read_text(question) or "", where, bool(question.audio_only)))

    words: list[SpokenText] = []
    lessons = db.session.execute(
        db.select(Question, Subject.name, Topic.title, Lesson.title, Lesson.game_type)
        .join(Lesson, Question.lesson_id == Lesson.id)
        .join(Topic, Question.topic_id == Topic.id)
        .join(Subject, Question.subject_id == Subject.id)
        .where(Question.question_sound.is_not(False)).order_by(Question.id)
    )
    for question, subject, topic, lesson, game_type in lessons:
        where = f"{subject} > {topic} > {lesson}"
        found.append(SpokenText(read_text(question) or "", where))
        words += [SpokenText(word, where) for word in tapped_words(question, game_type)]
    found += words
    found += [SpokenText(demo["question_text"], "Landing page") for demo in LANDING_DEMO_QUESTIONS if demo["question_sound"]]
    found += [SpokenText(line, "Game instructions") for line in sorted(_ui_lines())]

    once: dict[str, SpokenText] = {}
    for item in found:
        if spoken := spoken_form(item.text):
            once.setdefault(spoken, item._replace(text=spoken))
    return list(once.values())


def spoken_texts() -> list[str]:
    """Every text a button can read, in its spoken form: what the batch generates, listening questions
    first, then the other questions, then tapped words and the interface lines (`SPOKEN_UI_KEYS`)."""
    return [item.text for item in _spoken()]


def missing_clips() -> tuple[list[SpokenText], int]:
    """The spoken texts that have no clip in storage, and how many spoken texts there are."""
    spoken = _spoken()
    names = get_bucket().names(AUDIO_PREFIX)
    return [item for item in spoken if eleven_labs.audio_filename(item.text) not in names], len(spoken)


def generate_spoken_audio() -> tuple[int, int]:
    """Voice every spoken text that has no file yet (needs `TTS_ENABLED`), stopping after
    `GIVE_UP_AFTER_FAILURES` failures in a row: (texts with audio, spoken texts)."""
    texts = spoken_texts()
    ready = failures = 0
    for text in texts:
        if eleven_labs.generate_audio(text):
            ready += 1
            failures = 0
        else:
            failures += 1
            if failures >= GIVE_UP_AFTER_FAILURES:
                break
    return ready, len(texts)


def serve(filename: str) -> Response:
    """Answer `GET /audio/<filename>`: the stored file, else 404."""
    if not _FILENAME.fullmatch(filename) or not get_bucket().exists(eleven_labs.audio_key(filename)):
        abort(404)
    response = get_bucket().send(eleven_labs.audio_key(filename), eleven_labs.AUDIO_MIMETYPE)
    # The name is a hash of the text, so the file behind it never changes.
    response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
    return response
