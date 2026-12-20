"""Clay shadows must stay put: the answer button's move and shadow come from one animated value."""

from pathlib import Path

import pytest

pytestmark = pytest.mark.unit

SOURCE = (Path(__file__).parents[2] / "templates/components/mc_options.jx").read_text(encoding="utf-8")


def test_move_and_shadow_share_one_value() -> None:
    assert "transform: translate(var(--mc-shift), var(--mc-shift));" in SOURCE
    assert "box-shadow: calc(3px - var(--mc-shift)) calc(3px - var(--mc-shift)) 0 var(--mc-edge-now);" in SOURCE


def test_only_the_shared_value_is_animated() -> None:
    assert "--mc-shift 150ms ease-out" in SOURCE
    assert "transform 150ms" not in SOURCE
    assert "box-shadow 150ms ease-out" not in SOURCE
