"""The language list of the learner and volunteer surveys: one list, shown in the user's UI language.

Matching compares the stored names exactly (helpers/matching.py), so both surveys must offer the
same strings. A language added here changes who can match: a learner and a volunteer who both
tick Dari now share a language, where before neither could say so.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from helpers.survey_languages import SURVEY_LANGUAGES
from tests.support.auth import login_as
from tests.support.factories import make_learner, make_volunteer

pytestmark = pytest.mark.web

NEW = ("Farsi", "Dari", "Pashto", "Urdu")
ROOT = Path(__file__).resolve().parents[2]


def _offered(body: str) -> list[str]:
    return re.findall(r'<input[^>]*name="languages"[^>]*value="([^"]+)"', body) or re.findall(
        r'<input[^>]*value="([^"]+)"[^>]*name="languages"', body
    )


def _page(client, db_session, make, path, lang="en"):
    login_as(client, make(db_session))
    with client.session_transaction() as session:
        session["ui_lang"] = lang
    return client.get(path).get_data(as_text=True)


def test_the_list_has_the_languages_refugee_learners_speak():
    assert set(NEW) <= set(SURVEY_LANGUAGES)
    assert {"English", "Arabic", "Greek"} <= set(SURVEY_LANGUAGES)


def test_the_learner_survey_offers_the_whole_list(client, db_session):
    body = _page(client, db_session, make_learner, "/learner/survey")

    assert [v for v in _offered(body) if v != "None"] == list(SURVEY_LANGUAGES)


def test_the_volunteer_survey_offers_the_same_list(client, db_session):
    body = _page(client, db_session, make_volunteer, "/volunteer/survey")

    assert [v for v in _offered(body) if v != "None"] == list(SURVEY_LANGUAGES)


def test_names_are_shown_in_the_users_ui_language(client, db_session):
    arabic = json.loads((ROOT / "translations/ar.json").read_text(encoding="utf-8"))["learner"]["survey"]["language_arabic"]

    learner = _page(client, db_session, make_learner, "/learner/survey", lang="ar")

    assert arabic != "Arabic"
    assert arabic in learner


def test_the_volunteer_survey_shows_translated_names_too(client, db_session):
    arabic = json.loads((ROOT / "translations/ar.json").read_text(encoding="utf-8"))["learner"]["survey"]["language_arabic"]

    body = _page(client, db_session, make_volunteer, "/volunteer/survey", lang="ar")

    assert arabic in body


def test_every_language_has_a_translation_key():
    en = json.loads((ROOT / "translations/en.json").read_text(encoding="utf-8"))
    for name, key in SURVEY_LANGUAGES.items():
        node = en
        for part in key.split("."):
            node = node[part]
        assert node, name


def test_a_shared_new_language_makes_a_match_that_none_did_before():
    from helpers.matching import DEFAULT_WEIGHTS, SPREAD_PENALTY, Scorer

    def person(*names):
        return {"id": 1, "survey_data": {"age": 16, "languages": [{"language": n, "level": "Advanced"} for n in names]}}

    scorer = Scorer({"weights": DEFAULT_WEIGHTS, "spread": SPREAD_PENALTY})

    assert scorer.pair(person("Dari"), person("Dari")) > scorer.pair(person(), person("Dari"))
