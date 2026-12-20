"""Pre-generated ElevenLabs audio, served by the hash of its words.

A question never stores an audio URL. It points at `/audio/<md5 of "text:voice">.mp3` (`audio_url`).
`serve` sends that file if it is in storage, and is a 404 otherwise: a request never calls
ElevenLabs, and the page falls back to the browser's voice.

The files are made in one batch by `flask import-questions --sound` (`generate_spoken_audio`): every
text the app can read aloud (`spoken_texts`), skipping files that already exist. Run it after each
content import, translation change or voice change; until then, new words use the browser's voice.

Text is voiced in its spoken form (`spoken_form`): markup dropped, a blank (`___`, `{input}`) said
as "blank". A page that only has the words asks `POST /api/audio` (`lookup`, routes/api/audio.py) when someone
is signed in, or `GET /audio/speak?text=…` (`speak_redirect`) when not: both find the same file.

`audio_manifest` is the one list of everything that can be spoken or played, with where each file
lives. The batch (`generate_spoken_audio`), `flask audio-status` and the production readiness guard
(`helpers/learning/_placement_engine.py`) all read it. A bare sound (a letter's /s/, not its name)
is voiced from IPA (`ipa_speech`) unless a recorded clip overrides it.
"""

from __future__ import annotations

import html
import re
from collections.abc import Collection
from dataclasses import dataclass
from typing import Literal

from flask import Response, abort, jsonify, redirect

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
    # The skills check's spoken interface: a learner who cannot read hears every line.
    "learner.skills_check.sound_check",
    "learner.skills_check.dont_know",
    "learner.skills_check.practice_good",
    "learner.skills_check.practice_try",
    "learner.skills_check.part_done_title",
    "learner.skills_check.done_title",
    "learner.skills_check.strength_words",
    "learner.skills_check.strength_letters",
    "learner.skills_check.strength_reading",
    "learner.skills_check.strength_numbers",
    "learner.skills_check.slow_down",
    # Asked aloud when a learner is alone and answers the intake themselves.
    "learner.skills_check.intake.scripts_solo",
    "learner.skills_check.intake.schooling_solo",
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


#: The kinds of thing the manifest lists: words sent to TTS, a bare sound sent to TTS as IPA, a
#: recorded clip under `content/audio/` that only a person can make.
Kind = Literal["speech", "ipa", "clip"]

#: Where a manifest entry comes from. `skills_check` is what the production guard measures.
AUDIO_SOURCES = ("lessons", "placement", "skills_check", "landing_demo", "interface")

CLIP_PREFIX = "content/audio/"


@dataclass(frozen=True)
class AudioEntry:
    """One file the app can ask for: what is voiced (or the clip name), its bucket key, and the
    sources that need it."""

    kind: Kind
    text: str
    key: str
    sources: tuple[str, ...]


@dataclass(frozen=True)
class AudioStatus:
    """The manifest split by what the bucket holds."""

    present: list[AudioEntry]
    missing: list[AudioEntry]

    @property
    def ratio(self) -> float:
        """Share (0 to 1) of the entries that exist; 1 when there is nothing to speak."""
        total = len(self.present) + len(self.missing)
        return len(self.present) / total if total else 1.0


def ipa_speech(ipa: str) -> str:
    """The text sent to ElevenLabs to say the sound written `ipa`: the symbols between slashes (`/s/`).

    That is the form ElevenLabs documents for `eleven_v4` and `eleven_v3` ("Meet /ʃɪˈvɔːn/"); the
    older models would read the slashes out. Whether it comes out as the sound and not the letter's
    name is **not verified**: a person must listen (docs/learning/content.md). One place, because the
    file name hashes this text: change it and `flask audio-status` lists every clip to remake.
    """
    return f"/{ipa.strip()}/"


def ipa_url(ipa: str) -> str:
    """The URL the clip of the sound `ipa` is served from, whether or not it exists yet."""
    return f"/audio/{eleven_labs.audio_filename(ipa_speech(ipa))}"


def _speech_texts() -> list[tuple[str, str]]:
    """(source, text) for every text read aloud, before `spoken_form`."""
    from models import MapQuestion, Question
    from routes.base._public import LANDING_DEMO_QUESTIONS

    found: list[tuple[str, str]] = []
    rows = db.session.execute(
        db.select(Question.question_text, Question.options, Question.word_bank, Question.match_pairs)
    )
    for question_text, options, word_bank, match_pairs in rows:
        texts = [question_text, *_strings(options), *_strings(word_bank)]
        for pair in match_pairs if isinstance(match_pairs, list) else []:
            if isinstance(pair, dict):
                texts.extend(_strings([pair.get("left"), pair.get("right")]))
        found.extend(("lessons", text) for text in texts)
    for question_text, options in db.session.execute(db.select(MapQuestion.question_text, MapQuestion.options)):
        found.extend(("placement", text) for text in [question_text, *_strings(options)])
    found.extend(("landing_demo", text) for text in _strings([demo["question_text"] for demo in LANDING_DEMO_QUESTIONS]))
    found.extend(("interface", line) for line in _ui_lines())
    return found


def audio_manifest(sources: Collection[str] | None = None) -> list[AudioEntry]:
    """Everything the app can speak or play, one entry per bucket file.

    Args:
        sources (Collection[str] | None): Only entries needed by one of these `AUDIO_SOURCES`; all when omitted.

    Returns:
        list[AudioEntry]: Spoken words (`speech`), bare sounds voiced from IPA (`ipa`) and recorded
        clips (`clip`), sorted by key. An item with a recorded clip is a clip, whatever its IPA.
    """
    from models import SkillsCheckItem

    wanted = set(sources) if sources is not None else None
    entries: dict[str, tuple[Kind, str, set[str]]] = {}

    def add(kind: Kind, text: str, key: str, source: str) -> None:
        if wanted is None or source in wanted:
            entries.setdefault(key, (kind, text, set()))[2].add(source)

    for source, raw in _speech_texts():
        if spoken := spoken_form(raw):
            add("speech", spoken, eleven_labs.audio_key(eleven_labs.audio_filename(spoken)), source)
    for prompt, prompt_ipa, prompt_audio in db.session.execute(
        db.select(SkillsCheckItem.prompt, SkillsCheckItem.prompt_ipa, SkillsCheckItem.prompt_audio)
    ):
        if prompt_audio:
            add("clip", prompt_audio, CLIP_PREFIX + prompt_audio, "skills_check")
        elif prompt_ipa and prompt_ipa.strip():
            spoken = ipa_speech(prompt_ipa)
            add("ipa", spoken, eleven_labs.audio_key(eleven_labs.audio_filename(spoken)), "skills_check")
        elif spoken := spoken_form(prompt):
            add("speech", spoken, eleven_labs.audio_key(eleven_labs.audio_filename(spoken)), "skills_check")
    return [
        AudioEntry(kind, text, key, tuple(s for s in AUDIO_SOURCES if s in found))
        for key, (kind, text, found) in sorted(entries.items())
    ]


def audio_status(sources: Collection[str] | None = None) -> AudioStatus:
    """The manifest (or its `sources`) split into what the bucket has and what it lacks."""
    bucket = get_bucket()
    present: list[AudioEntry] = []
    missing: list[AudioEntry] = []
    for entry in audio_manifest(sources):
        (present if bucket.exists(entry.key) else missing).append(entry)
    return AudioStatus(present, missing)


def spoken_texts() -> set[str]:
    """Every text the app can read aloud, in its spoken form: the `speech` entries of the manifest."""
    return {entry.text for entry in audio_manifest() if entry.kind == "speech"}


def generate_spoken_audio() -> tuple[int, int]:
    """Voice every `speech` and `ipa` entry that has no file yet (needs `TTS_ENABLED`), stopping after
    `GIVE_UP_AFTER_FAILURES` failures in a row: (entries with audio, entries to voice). Recorded
    clips are not made here."""
    texts = [entry.text for entry in audio_manifest() if entry.kind != "clip"]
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


def lookup(text: object = None, ipa: object = None) -> Response | tuple[Response, int]:
    """Answer `POST /api/audio`: the stored clip of `text` (or of the bare sound `ipa`).

    A 400 when there is nothing to say (not a string, blank, or longer than `MAX_SPOKEN_CHARS`);
    a 404 when the clip was never made. It never calls ElevenLabs.
    """
    if ipa is not None:
        spoken = ipa_speech(ipa) if isinstance(ipa, str) and ipa.strip() and len(ipa) <= 40 else None
    else:
        spoken = spoken_form(text) if isinstance(text, str) and len(text) <= MAX_SPOKEN_CHARS else None
    if not spoken:
        return jsonify({"error": "nothing_to_say"}), 400
    key = eleven_labs.audio_key(eleven_labs.audio_filename(spoken))
    if not get_bucket().exists(key):
        return jsonify({"error": "audio_missing"}), 404
    response = get_bucket().send(key, eleven_labs.AUDIO_MIMETYPE)
    response.headers["Cache-Control"] = "private, max-age=86400"
    return response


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
