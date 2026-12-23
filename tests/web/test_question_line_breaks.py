"""A newline in `question_text` shows as a new line wherever a question is drawn."""

import pytest

from tests.support.assertions import assert_success
from tests.support.auth import login_as
from tests.support.factories import make_admin, make_learner, make_learning_content
from tests.support.html import parse

pytestmark = pytest.mark.web

TWO_TURNS = "Do you like tea?\nYes, I do."


def _by_id(page, element_id):
    [element] = [e for e in page.find_all() if e.attrs.get("id") == element_id]
    return element


def _raw_text(element):
    return "".join(n if isinstance(n, str) else _raw_text(n) for n in element.nodes)


def _learner_page(client, db_session, school, teacher, game_type=None, path=None, **learner_fields):
    _, _, lesson, _ = make_learning_content(db_session, game_type=game_type)
    learner = make_learner(db_session, school, teacher, **learner_fields)
    db_session.commit()
    login_as(client, learner)
    game = game_type.replace("_", "-") if game_type else "questions"
    url = path or f"/learner/learn/{game}/{lesson.id}"
    return parse(assert_success(client.get(url, follow_redirects=True)).get_data(as_text=True))


@pytest.mark.parametrize("game_type", [None, "rocket", "word_storm", "garden_grow", "potion_workshop"])
def test_quiz_and_games_keep_line_breaks(client, db_session, school, teacher, game_type):
    page = _learner_page(client, db_session, school, teacher, game_type)

    assert "whitespace-pre-line" in _by_id(page, "questionText").classes


@pytest.mark.parametrize("element_id", ["question-text", "question-text-title"])
def test_placement_test_keeps_line_breaks(client, db_session, school, teacher, element_id):
    page = _learner_page(client, db_session, school, teacher, path="/learner/map",
                         completed_map_test=False)
    element = _by_id(page, element_id)

    assert "whitespace-pre-line" in element.classes
    # The template's own indentation must not turn into blank lines while the page loads.
    assert _raw_text(element) == _raw_text(element).strip()


def test_landing_demo_keeps_line_breaks(client, db_session):
    page = parse(assert_success(client.get("/")).get_data(as_text=True))

    assert "whitespace-pre-line" in _by_id(page, "demoQuestion").classes


def test_database_console_shows_and_edits_line_breaks(client, db_session):
    _, _, _, question = make_learning_content(db_session)
    question.question_text = TWO_TURNS
    login_as(client, make_admin(db_session))
    db_session.commit()

    body = assert_success(client.get("/admin/db/table/questions")).get_data(as_text=True)
    [cell] = [td for td in parse(body).find_all("td") if td.attrs.get("data-col") == "question_text"]
    shown = cell.find("span", "cell-display")

    assert "whitespace-pre-line" in shown.classes
    assert _raw_text(shown) == TWO_TURNS
    # A one-line <input> drops newlines, so saving a cell would join the turns.
    assert "createElement('textarea')" in body
