"""The skill registry: every skill a profile can hold a status for, and the fixed lists behind them.

A skill has a stable string ID (the profile, the item bank and topic tags all use it), a strand, the
part of the skills check it belongs to, and the thresholds that turn an answer count into a status.
Language-specific skills carry the target-language prefix `en.`, so a Greek strand could be added as
`el.*` without a schema change. The registry lives in code, not in content, so a content prune never
touches it. Pure data: nothing here reads a request or the database.

Registry order is the order the profile card shows skills in, within each strand. The order the test
asks them in is the engine's own queue.
"""

from dataclasses import dataclass
from typing import Literal

__all__ = [
    "DOMAINS",
    "INTAKE_LANGUAGES",
    "LEGACY_SCALE",
    "LETTERS",
    "LETTER_SETS",
    "OTHER_LANGUAGE",
    "PARTS",
    "SCHEMA_VERSION",
    "SCRIPTS",
    "SIGHT_WORDS",
    "SIGHT_WORD_SETS",
    "SKILLS",
    "STRANDS",
    "STRAND_LABEL_KEYS",
    "TAXONOMY_RENAMES",
    "TAXONOMY_VERSION",
    "SkillDef",
    "skills_in_strand",
]

#: `YYYY.N`. Adding a skill bumps N: older profiles simply lack it and read as `not_assessed`.
TAXONOMY_VERSION = "2027.1"
#: Changing the JSON shape of a profile bumps this, with an upgrader from every older version.
SCHEMA_VERSION = 1
#: Old skill ID → new skill ID, applied by `upgrade_profile` when a skill is renamed or split.
TAXONOMY_RENAMES: dict[str, str] = {}

#: The placement scale a profile is projected onto (`Learner.subject_levels`) and that a coarse
#: profile is read from.
LEGACY_SCALE = "English"

Strand = Literal["oral", "print", "code", "num"]
Kind = Literal["block", "set", "tutor", "sweep"]

STRANDS: tuple[Strand, ...] = ("oral", "print", "code", "num")
STRAND_LABEL_KEYS: dict[str, str] = {strand: f"skills.strand.{strand}" for strand in STRANDS}
#: Part 1 "Words and letters" holds the first three strands, Part 2 "Numbers" the last.
PARTS: dict[int, tuple[Strand, ...]] = {1: ("oral", "print", "code"), 2: ("num",)}

#: Letter-sound sets in the order the path teaches them (Letters and Sounds style). The last three
#: sets hold letters the path does not yet teach as sounds; they are tested all the same.
LETTER_SETS: tuple[tuple[str, ...], ...] = (
    ("s", "a", "t", "p"),
    ("i", "n", "m", "d"),
    ("g", "o", "c", "k"),
    ("e", "u", "r", "h"),
    ("b", "f", "l"),
    ("j", "v", "w", "x"),
    ("y", "z", "q"),
)
LETTERS: tuple[str, ...] = tuple(letter for letter_set in LETTER_SETS for letter in letter_set)

#: The path's twenty sight words, in sets of five in path order.
SIGHT_WORD_SETS: tuple[tuple[str, ...], ...] = (
    ("the", "and", "can", "see", "not"),
    ("for", "here", "come", "make", "find"),
    ("they", "what", "was", "but", "with"),
    ("been", "had", "from", "then", "does"),
)
SIGHT_WORDS: tuple[str, ...] = tuple(word for word_set in SIGHT_WORD_SETS for word in word_set)

#: Survival-vocabulary domains tagged on oral items.
DOMAINS: tuple[str, ...] = (
    "self_greetings",
    "body_health",
    "school_classroom",
    "food_shopping",
    "transport_places",
    "time_days",
    "home_family",
    "help_safety",
)

#: Home-language codes the intake offers, each with the language's own name in its own script.
#: Data, not translation keys: an endonym must look the same in every UI language.
INTAKE_LANGUAGES: dict[str, str] = {
    "ar": "العربية",
    "fa": "فارسی",
    "prs": "دری",
    "ps": "پښتو",
    "ur": "اردو",
    "ckb": "کوردی (سۆرانی)",
    "kmr": "Kurmancî",
    "so": "Soomaali",
    "ti": "ትግርኛ",
    "am": "አማርኛ",
    "ln": "Lingála",
    "fr": "Français",
    "en": "English",
    "bn": "বাংলা",
    "pa": "ਪੰਜਾਬੀ / پنجابی",
    "rhg": "Ruáingga",
    "tr": "Türkçe",
    "uk": "Українська",
    "sw": "Kiswahili",
}
#: The intake's catch-all language code. It has no endonym, so staff screens show a translated label.
OTHER_LANGUAGE = "other"

#: ISO 15924 codes the intake records for "which scripts can they read", each with the translation
#: key staff screens show it under.
SCRIPTS: dict[str, str] = {
    "Arab": "skills.intake.script_arab",
    "Latn": "skills.intake.script_latn",
    "Cyrl": "skills.intake.script_cyrl",
    "Ethi": "skills.intake.script_ethi",
    "Beng": "skills.intake.script_beng",
    "Deva": "skills.intake.script_deva",
    "other": "skills.intake.script_other",
}


@dataclass(frozen=True, slots=True)
class SkillDef:
    """One skill of the taxonomy.

    `block_size`, `secure_at` and `emerging_at` are counts: for a block, the items served and the
    correct answers that make it secure or emerging; for a set, the count of known or likely
    targets (`targets`) that does. `options` is how many answer choices an item shows, 0 for items
    the helper marks or the learner builds.
    """

    id: str
    strand: Strand
    part: Literal[1, 2]
    kind: Kind
    options: Literal[0, 2, 4]
    block_size: int
    secure_at: int
    emerging_at: int
    targets: tuple[str, ...] | None = None

    @property
    def label_key(self) -> str:
        """The translation key of the skill's staff-facing name."""
        return "skills.skill." + self.id.replace(".", "_")


def _block(skill_id: str, strand: Strand, options: Literal[2, 4] = 4) -> SkillDef:
    """A scored block: 5 items with 4 options (4 correct is secure), 8 with 2 (7 correct is secure)."""
    part = 2 if strand == "num" else 1
    size, secure, emerging = (5, 4, 3) if options == 4 else (8, 7, 6)
    return SkillDef(skill_id, strand, part, "block", options, size, secure, emerging)


def _tutor(skill_id: str, strand: Strand, *, size: int = 5) -> SkillDef:
    """A block the helper marks: 4 items for speaking, 5 for the rest."""
    part = 2 if strand == "num" else 1
    secure, emerging = (3, 1) if size == 4 else (4, 2)
    return SkillDef(skill_id, strand, part, "tutor", 0, size, secure, emerging)


def _numerals_1digit() -> SkillDef:
    """Numerals 0-9, with one item-level fact: whether the learner knows the Eastern Arabic digits."""
    return SkillDef("num.numerals_1digit", "num", 2, "block", 4, 5, 4, 3, ("eastern_arabic",))


def _set(skill_id: str, targets: tuple[str, ...], secure: int, emerging: int) -> SkillDef:
    return SkillDef(skill_id, "code", 1, "set", 4, len(targets), secure, emerging, targets)


_REGISTRY: tuple[SkillDef, ...] = (
    # Oral English: no reading needed.
    _block("en.oral.vocab_core", "oral"),
    _block("en.oral.vocab_extended", "oral"),
    SkillDef("en.oral.domains", "oral", 1, "sweep", 4, 6, 5, 3),
    _block("en.oral.listening_instructions", "oral"),
    _block("en.oral.listening_sentences", "oral"),
    _tutor("en.oral.speaking", "oral", size=4),
    # Print and letters.
    _block("print.concepts", "print", 2),
    _block("print.letter_shapes", "print"),
    # Reading code: phonics, decoding, reading, spelling, grammar.
    _set("en.code.letter_sounds", LETTERS, 22, 6),
    _tutor("en.code.letter_sounds_spoken", "code"),
    _block("en.phon.syllables", "code"),
    _block("en.phon.initial_sound", "code"),
    _block("en.phon.rhyme", "code"),
    _block("en.phon.blending", "code"),
    _block("en.code.decoding_cvc", "code"),
    _block("en.code.decoding_digraphs", "code"),
    _block("en.code.decoding_long_vowels", "code"),
    _set("en.code.sight_words", SIGHT_WORDS, 16, 5),
    SkillDef("en.spelling.cvc", "code", 1, "block", 0, 4, 3, 2),
    _block("en.read.sentences", "code"),
    _block("en.read.passage", "code"),
    _block("en.grammar.basic", "code"),
    _block("en.grammar.present", "code"),
    _block("en.grammar.past", "code"),
    # Numbers.
    _block("num.quantity", "num", 2),
    _numerals_1digit(),
    _block("num.numerals_2digit", "num"),
    _block("num.numerals_multidigit", "num"),
    _block("en.num.number_words", "num"),
    _block("num.money", "num"),
    _block("num.time_dates", "num"),
    _tutor("num.counting", "num"),
)

SKILLS: dict[str, SkillDef] = {skill.id: skill for skill in _REGISTRY}


def skills_in_strand(strand: str) -> list[SkillDef]:
    """The skills of one strand, in registry order."""
    return [skill for skill in SKILLS.values() if skill.strand == strand]
