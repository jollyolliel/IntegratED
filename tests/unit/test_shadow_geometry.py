"""Clay shadows must stay put: on hover and press, translate + shadow equals the resting shadow."""

import re
from pathlib import Path

import pytest

pytestmark = pytest.mark.unit

SOURCE = (Path(__file__).parents[2] / "templates/components/mc_options.jx").read_text(encoding="utf-8")


def _px(pattern: str, selector: str) -> float:
    rule = re.search(rf"(?m)^\s*{re.escape(selector)}\s*\{{([^}}]*)\}}", SOURCE)
    assert rule, f"no rule for {selector}"
    value = re.search(pattern, rule[1])
    assert value, f"{selector} lacks {pattern}"
    return float(value[1])


@pytest.mark.parametrize("state", [":hover:not(:disabled)", ":active:not(:disabled)"])
def test_answer_button_shadow_edge_does_not_move(state: str) -> None:
    resting = _px(r"box-shadow:\s*([\d.]+)px", ".mc-option")
    moved = _px(r"translate\((-?[\d.]+)px", f".mc-option{state}")
    shadow = _px(r"box-shadow:\s*([\d.]+)px", f".mc-option{state}")
    assert moved + shadow == resting
