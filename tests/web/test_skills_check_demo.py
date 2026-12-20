"""A demonstration comes before the first practice item of each format, once per check.

The learner cannot read, so the voice says the prompt while a hand taps the right answer. Only a
demo carries the answer (a scored item never does); a reload shows the demo again until it is done.
"""

from __future__ import annotations

from dataclasses import replace

import pytest

from tests.support.auth import login_as
from tests.support.factories import make_learner
from tests.support.skills_bank import seed_bank

pytestmark = pytest.mark.web

STEP = "/api/skills-check/step"
ANSWERS = {"helper_present": "yes", "scripts": [], "name_writing": "cannot", "schooling": "none",
           "english": "none", "keyboard": "no"}


@pytest.fixture
def learner(app, monkeypatch, db_session, school):
    monkeypatch.setitem(app.config, "SETTINGS", replace(app.config["SETTINGS"], skills_check_mode="opt_in"))
    seed_bank(db_session)
    made = make_learner(db_session, school, completed_map_test=False, placement_engine="skills_check", subject_levels={})
    db_session.commit()
    return made


def _post(client, **body):
    return client.post(STEP, json=body).get_json()


def _to_first_demo(client):
    payload = _post(client, action="start")
    while payload["kind"] == "intake":
        payload = _post(client, action="intake", intake_step=payload["step"], intake_value=ANSWERS[payload["step"]])
    return payload


def test_the_first_practice_item_is_preceded_by_a_demo_that_shows_the_answer(client, learner):
    login_as(client, learner)

    demo = _to_first_demo(client)

    assert demo["kind"] == "demo"
    assert demo["practice"] is True
    assert demo["answer"] in {option["value"] for option in demo["options"]}
    assert demo["format"] == "glyph2"
    assert demo["item_id"]


def test_done_with_the_demo_serves_the_same_practice_item(client, learner):
    login_as(client, learner)
    demo = _to_first_demo(client)

    item = _post(client, action="demo_done")

    assert item["kind"] == "item" and item["practice"] is True
    assert item["item_id"] == demo["item_id"]
    assert "answer" not in item


def test_a_reload_before_the_demo_is_done_shows_it_again(client, learner):
    login_as(client, learner)
    demo = _to_first_demo(client)

    again = _post(client, action="start")

    assert again == demo


def test_a_demo_is_shown_once_per_format(client, learner):
    login_as(client, learner)
    demo = _to_first_demo(client)
    formats = [demo["format"]]
    payload = _post(client, action="demo_done")
    for _ in range(120):
        if payload["kind"] == "practice_feedback":
            payload = payload["next"]
        if payload["kind"] == "demo":
            formats.append(payload["format"])
            payload = _post(client, action="demo_done")
            continue
        if payload["kind"] != "item":
            break
        if payload["content_type"] == "tutor_check":
            body = {"tutor_mark": "yes"}
        elif payload["content_type"] == "word_build":
            body = {"tiles": ["c", "a", "t"]}
        else:
            body = {"answer": "a"}
        payload = _post(client, action="answer", item_id=payload["item_id"], **body)

    assert len(formats) == len(set(formats)) >= 2


def test_demo_done_with_nothing_to_demonstrate_changes_nothing(client, learner):
    login_as(client, learner)
    payload = _post(client, action="start")

    reply = _post(client, action="demo_done")

    assert reply == payload


def test_a_tutor_item_has_no_demo(client, learner):
    login_as(client, learner)
    seen = set()
    payload = _to_first_demo(client)
    for _ in range(200):
        if payload["kind"] == "demo":
            seen.add(payload["format"])
            payload = _post(client, action="demo_done")
        elif payload["kind"] == "practice_feedback":
            payload = payload["next"]
        elif payload["kind"] == "item":
            body = ({"tutor_mark": "yes"} if payload["content_type"] == "tutor_check"
                    else {"tiles": ["c", "a", "t"]} if payload["content_type"] == "word_build" else {"answer": "a"})
            payload = _post(client, action="answer", item_id=payload["item_id"], **body)
        else:
            break

    assert seen and seen <= {"glyph2", "glyph4", "photo2", "photo4"}
