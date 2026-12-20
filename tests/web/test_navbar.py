"""The header's desktop bar can hand over to the compact menu (issue #41)."""

from __future__ import annotations

from pathlib import Path

import pytest

pytestmark = pytest.mark.web

NAV_CSS = Path(__file__).parents[2] / "static" / "css" / "components" / "nav.css"


def test_header_marks_both_bars_so_the_compact_swap_can_target_them(client, authenticated_teacher):
    html = client.get("/teacher/people").get_data(as_text=True)

    for hook in ("nav-desktop", "nav-mobile-bar", "nav-mobile-menu", "nav-links-group"):
        assert hook in html


def test_nav_links_never_wrap_and_compact_mode_swaps_the_bars():
    css = NAV_CSS.read_text()

    assert "white-space: nowrap" in css
    assert "header[data-nav-compact] .nav-desktop" in css
    assert "header[data-nav-compact] .nav-mobile-bar" in css
    assert "header[data-nav-compact] .nav-mobile-menu" in css
