"""Clay shadows must stay put: a selectable option's move and shadow come from one animated value."""

import re
from pathlib import Path

import pytest

pytestmark = pytest.mark.unit

ROOT = Path(__file__).parents[2]
CSS = re.sub(r"/\*.*?\*/", "", (ROOT / "static/css/components/buttons.css").read_text(encoding="utf-8"), flags=re.DOTALL)
RULES = "\n".join(f"{selector.strip()} {{{body}}}" for selector, body in re.findall(r"([^{}]+)\{([^{}]*)\}", CSS)
                  if ".clay-option" in selector)


def test_move_and_shadow_share_one_value() -> None:
    offset = "calc(var(--clay-offset) - var(--opt-shift))"
    assert "transform: translate(var(--opt-shift), var(--opt-shift));" in RULES
    assert f"box-shadow: {offset} {offset} 0 var(--opt-edge-now);" in RULES
    # Declared once: a state sets the shift and the colour, never a move or a shadow of its own.
    assert RULES.count("transform:") == 1
    assert RULES.count("box-shadow:") == 1


def test_only_the_shared_value_is_animated() -> None:
    assert "--opt-shift 150ms ease-out" in RULES
    assert "transform 150ms" not in RULES
    assert "box-shadow 150ms" not in RULES


@pytest.mark.parametrize("path", [
    "templates/components/mc_options.jx", "static/css/pages/donations.css", "static/css/pages/games.css",
    "static/css/pages/game-match-up.css", "static/css/pages/game-garden-grow.css", "static/css/pages/game-potion-workshop.css",
])
def test_a_consumer_leaves_the_geometry_to_the_option(path: str) -> None:
    source = (ROOT / path).read_text(encoding="utf-8")
    ours = [body for selector, body in re.findall(r"([^{}]+)\{([^{}]*)\}", source)
            if re.search(r"\.(mc-option|amount-btn|school-tile|game-answer|mu-tile|gg-spend|pw-scroll|pw-bottle)(?![\w-]|::)", selector)]

    assert ours
    assert not [body for body in ours if re.search(r"(?<![\w-])(box-shadow|transform|translate)\s*:", body)]
