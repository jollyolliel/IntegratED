"""A clickable's shadow edge (translate + shadow offset) must equal its resting offset.

Hand-written numbers drifted (.mc-option rested at 3px, hovered to 3.5px and pressed to
2.5px), so the pick-an-answer buttons derive hover/press from the clay geometry tokens.
"""

import re
from pathlib import Path

import pytest

pytestmark = pytest.mark.unit

MC_OPTIONS = Path("templates/components/mc_options.jx").read_text()


def _rule(selector: str) -> str:
    # The header comment also shows `.mc-option { … }` examples; only look in the <style> block.
    css = MC_OPTIONS.split("<style>", 1)[1]
    match = re.search(re.escape(selector) + r"\s*\{([^}]*)\}", css)
    assert match, selector
    return match.group(1)


def test_mc_option_rests_on_the_clay_offset_token():
    assert "box-shadow: var(--clay-offset) var(--clay-offset) 0" in _rule(".mc-option")


def test_mc_option_hover_lift_and_shadow_growth_use_the_same_token():
    hover = _rule(".mc-option:hover:not(:disabled)")
    assert (
        "translate(calc(-1 * var(--clay-lift)), calc(-1 * var(--clay-lift)))" in hover
    )
    assert "calc(var(--clay-offset) + var(--clay-lift))" in hover


def test_mc_option_press_sink_and_shadow_shrink_use_the_same_token():
    active = _rule(".mc-option:active:not(:disabled)")
    assert "translate(var(--clay-press), var(--clay-press))" in active
    assert "calc(var(--clay-offset) - var(--clay-press))" in active


# Every property a clickable animates must share one curve (and the move and shadow one
# duration), otherwise the border colour settles on a different beat from the shadow.
CLICKABLES = [
    ("templates/components/mc_options.jx", ".mc-option"),
    ("static/css/components/buttons.css", ".btn-clay"),
    ("static/css/components/buttons.css", ".btn-google"),
    ("static/css/components/buttons.css", ".btn-lang"),
    ("static/css/components/buttons.css", ".audio-play-btn"),
    ("static/css/components/cards.css", ".quick-action-card, .quick-action-card-green"),
    ("static/css/pages/donations.css", ".amount-btn"),
    ("static/css/pages/donations.css", ".donation-submit-btn"),
]


@pytest.mark.parametrize(("path", "selector"), CLICKABLES)
def test_clickable_transitions_share_one_curve(path, selector):
    text = Path(path).read_text()
    text = text.split("<style>", 1)[
        -1
    ]  # a .jx header comment also quotes `.mc-option { … }`
    start = (
        text.index(selector + " {")
        if (selector + " {") in text
        else text.index(selector)
    )
    body = text[text.index("{", start) : text.index("}", start)]
    match = re.search(r"transition:([^;]*);", body)
    assert match, selector
    parts = [p.strip() for p in match.group(1).split(",") if p.strip()]
    curves = {p.split()[-1] for p in parts}
    durations = {p.split()[-2] for p in parts}
    assert curves == {"ease-out"}, (selector, parts)
    assert len(durations) == 1, (selector, parts)
