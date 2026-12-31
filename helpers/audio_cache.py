"""Pre-generated ElevenLabs audio, served by the hash of its words.

A question never stores an audio URL. It points at `/audio/<md5 of "text:voice">.mp3` (`audio_url`).
`serve` sends that file if it is in storage, and is a 404 otherwise: a request never calls
ElevenLabs, and the page falls back to the browser's voice. A question whose `question_sound` is
off has no audio at all: nothing is generated for it and its page shows no speaker.

The files are made in one batch by `flask import-questions --sound` (`generate_spoken_audio`): every
text the app can read aloud (`spoken_texts`), skipping files that already exist. Run it after each
content import, translation change or voice change; until then, new words use the browser's voice.

Text is voiced in its spoken form (`spoken_form`): markup dropped, a blank (`___`, `{input}`) said
as "blank". A page that only has the words calls `/audio/speak?text=…` (`speak_redirect`), which
points it at the file for those words.
"""

from __future__ import annotations

import html
import re

from flask import Response, abort, redirect

from extensions import db
from helpers import eleven_labs
from helpers.storage import get_bucket

#: The batch stops after this many failures in a row: ElevenLabs is down or the key is wrong, and
#: each further text would only wait out its own timeout.
GIVE_UP_AFTER_FAILURES = 3

_FILENAME = re.compile(r"[0-9a-f]{32}\.mp3")
#: `/audio/speak` refuses longer text: no read-aloud is this long, and it bounds the work per request.
MAX_SPOKEN_CHARS = 2000

# `[^<>]` rather than `[^>]`: a run of unclosed `<` then costs linear time, not quadratic.
_TAG = re.compile(r"<[^<>]*>")
_BLANK = re.compile(r"_{2,}|\{input\}")
_SPACE = re.compile(r"\s+")
_SPACE_BEFORE_PUNCTUATION = re.compile(r" ([.,!?;:])")

#: Interface lines a game reads aloud (as well as its questions), voiced in every language.
SPOKEN_UI_KEYS = (
    "learner.match_up.instruction",
    "learner.potion_workshop.book_title_first",
    "learner.potion_workshop.book_title_next",
)

def spoken_form(text: str | None) -> str:
    """`text` as it is said: markup dropped, entities decoded, a blank said as "blank", spaces
    collapsed. Empty when there is nothing to say."""
    plain = html.unescape(_TAG.sub(" ", text or ""))
    # A dropped tag leaves a space, so `<b>box</b>.` reads "box ." until the space is closed up.
    return _SPACE_BEFORE_PUNCTUATION.sub(r"\1", _SPACE.sub(" ", _BLANK.sub("blank", plain))).strip()


def audio_url(text: str | None) -> str | None:
    """The URL the audio of `text` is served from, whether or not it exists yet; None when there is
    nothing to say."""
    spoken = spoken_form(text)
    return f"/audio/{eleven_labs.audio_filename(spoken)}" if spoken else None


def _strings(values: object) -> list[str]:
    return [value for value in values if isinstance(value, str)] if isinstance(values, list) else []


def _ui_lines() -> set[str]:
    """Each of `SPOKEN_UI_KEYS` in every language that has it."""
    from helpers.i18n import NATIVE_LANGS, _load_json, _resolve

    lines: set[str] = set()
    for lang in NATIVE_LANGS:
        tree = _load_json(lang)
        if tree:
            lines.update(line for key in SPOKEN_UI_KEYS if (line := _resolve(tree, key)))
    return lines


def spoken_texts() -> set[str]:
    """Every text the app can read aloud, in its spoken form: what the batch generates.

    Returns:
        set[str]: Of each question with audio (`question_sound` not False): lesson question text,
        options, word banks and Match Up pairs, placement question text and options, and the
        landing demo's question text. Then the `SPOKEN_UI_KEYS` lines.
    """
    from models import MapQuestion, Question
    from routes.base._public import LANDING_DEMO_QUESTIONS

    texts: set[str] = set()
    rows = db.session.execute(
        db.select(Question.question_text, Question.options, Question.word_bank, Question.match_pairs)
        .where(Question.question_sound.is_not(False))
    )
    for question_text, options, word_bank, match_pairs in rows:
        texts.add(question_text)
        texts.update(_strings(options))
        texts.update(_strings(word_bank))
        for pair in match_pairs if isinstance(match_pairs, list) else []:
            if isinstance(pair, dict):
                texts.update(_strings([pair.get("left"), pair.get("right")]))
    placement_rows = db.session.execute(
        db.select(MapQuestion.question_text, MapQuestion.options).where(MapQuestion.question_sound.is_not(False))
    )
    for question_text, options in placement_rows:
        texts.add(question_text)
        texts.update(_strings(options))
    texts.update(_strings([demo["question_text"] for demo in LANDING_DEMO_QUESTIONS if demo["question_sound"]]))
    texts.update(_ui_lines())
    return {spoken for text in texts if (spoken := spoken_form(text))}


def generate_spoken_audio() -> tuple[int, int]:
    """Voice every spoken text that has no file yet (needs `TTS_ENABLED`), stopping after
    `GIVE_UP_AFTER_FAILURES` failures in a row: (texts with audio, spoken texts)."""
    texts = sorted(spoken_texts())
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


def speak_redirect(text: str | None):
    """Answer `GET /audio/speak?text=…`: a redirect to the file for `text` (itself a 404 if it was
    never generated); a 404 when there is nothing to say or the text is over `MAX_SPOKEN_CHARS`."""
    if text and len(text) > MAX_SPOKEN_CHARS:
        abort(404)
    url = audio_url(text)
    if url is None:
        abort(404)
    return redirect(url)


def serve(filename: str) -> Response:
    """Answer `GET /audio/<filename>`: the stored file, else 404."""
    if not _FILENAME.fullmatch(filename) or not get_bucket().exists(eleven_labs.audio_key(filename)):
        abort(404)
    response = get_bucket().send(eleven_labs.audio_key(filename), eleven_labs.AUDIO_MIMETYPE)
    # The name is a hash of the text, so the file behind it never changes.
    response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
    return response
