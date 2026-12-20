"""The skills check page's three components: SkillOptions, TutorSheet and WordBuild.

The learner cannot read, so nothing a learner must understand rides on text; and a letter test must
not give the options a second cue (A to D) that the letters themselves are being tested against.
"""

from __future__ import annotations

import re

import pytest

from tests.support.html import parse
from tests.support.jx import imports as _imports

pytestmark = pytest.mark.unit


def _options(render_jx, **kwargs):
    return render_jx(_imports("SkillOptions") + "<SkillOptions />", **kwargs)


def _template(html: str, template_id: str):
    return parse(html).find("template", None) if template_id is None else next(
        t for t in parse(html).find_all("template") if t.attrs.get("id") == template_id
    )


# ── SkillOptions ─────────────────────────────────────────────────────


def test_skill_options_renders_glyphs_ltr_in_rtl(render_jx):
    html = _options(render_jx, lang="ar")
    tile = _template(html, "skill-option-template").find("button")

    # The page mirrors in Arabic; the letter, number or word in a tile never does.
    assert tile.find("span", "sk-glyph").attrs["dir"] == "ltr"
    assert "unicode-bidi: isolate" in html


def test_skill_options_has_no_letter_labels(render_jx):
    html = _options(render_jx)
    tile = _template(html, "skill-option-template").find("button")

    visible = tile.all_text
    assert not re.search(r"\b[A-F]\b", visible)
    # A shape and a colour tell the tiles apart, hidden from screen readers.
    assert tile.find("span", "sk-mark").attrs["aria-hidden"] == "true"
    for shape in ("circle", "square", "triangle", "diamond"):
        assert f"sk-mark-{shape}" in html


def test_skill_options_labels_are_neutral_and_the_picture_has_no_alt(render_jx):
    html = _options(render_jx)
    tile = _template(html, "skill-option-template").find("button")

    assert tile.find("img").attrs["alt"] == ""  # alt text would announce the answer
    assert "Picture {n} of {total}" in html
    assert "aria-label" in html


def test_skill_options_fits_a_phone_two_by_two(render_jx):
    html = _options(render_jx)

    assert "minmax(150px" in html
    assert "gap: 0.75rem" in html or "gap:0.75rem" in html


def test_skill_options_script_api(render_jx):
    html = _options(render_jx)

    assert "window.SkillOptions" in html
    for name in ("render", "lock", "mark", "selected"):
        assert re.search(rf"\b{name}\b", html)


# ── TutorSheet ───────────────────────────────────────────────────────


def _sheet(render_jx, **kwargs):
    return parse(render_jx(_imports("TutorSheet") + "<TutorSheet />", **kwargs))


def test_tutor_sheet_has_three_mark_buttons(render_jx):
    sheet = _sheet(render_jx).find("section", "sk-sheet")

    marks = [b for b in sheet.find_all("button") if b.attrs.get("data-mark")]
    assert [b.attrs["data-mark"] for b in marks] == ["yes", "no", "unsure"]
    assert [b.all_text for b in marks] == ["Said it", "Not yet", "Not sure"]
    assert all(b.find("svg") for b in marks)  # shape first: a tick, a cross, a question mark


def test_tutor_sheet_has_a_criterion_a_no_helper_button_and_the_briefing(render_jx):
    sheet = _sheet(render_jx).find("section", "sk-sheet")

    assert sheet.find("p", "sk-criterion").attrs["id"] == "tutor-criterion"
    assert any("data-no-helper" in b.attrs for b in sheet.find_all("button"))
    briefing = sheet.find("div", "sk-briefing")
    assert "Don't say or mouth the answer." in briefing.all_text
    assert "'Not sure' is fine." in briefing.all_text


def test_tutor_sheet_is_a_distinct_helper_card_with_big_buttons(render_jx):
    root = _sheet(render_jx)
    sheet = root.find("section", "sk-sheet")

    assert "Helper's turn" in sheet.all_text
    assert sheet.find("svg")  # the hand-over icon
    css = re.search(r"\.sk-mark-btn\s*\{[^}]*\}", render_jx(_imports("TutorSheet") + "<TutorSheet />"))
    assert css and "min-height: 3.5rem" in css.group(0)  # 56px


# ── WordBuild ────────────────────────────────────────────────────────


def test_word_build_holds_ltr_slots_and_tiles(render_jx):
    html = render_jx(_imports("WordBuild") + "<WordBuild />")
    root = parse(html).find("div", "sk-wordbuild")

    assert root.find("div", "wb-slots").attrs["dir"] == "ltr"
    assert root.find("div", "wb-tiles").attrs["dir"] == "ltr"
    assert "window.WordBuild" in html
    assert "draggable" not in html and "dragstart" not in html  # no HTML5 drag: it has no touch fallback
