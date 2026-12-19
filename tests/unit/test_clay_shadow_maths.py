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
