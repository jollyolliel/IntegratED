"""Checks over every compiled template. jx raises on a name nothing defines, but only when the line
that reads it renders, so these read the compiled code instead of waiting for a page to reach it."""

from __future__ import annotations

import ast

import pytest
from jx.tools import check_all

from helpers.jx_catalog import COMPILED, TEMPLATES, build_catalog
from helpers.render import template_globals

pytestmark = pytest.mark.unit


def _required_globals(tree: ast.AST) -> set[str]:
    """The names a compiled module reads as `_globals["name"]`: neither set in the file nor guarded
    by `default()` or `is_defined()`."""
    return {
        node.slice.value
        for node in ast.walk(tree)
        if isinstance(node, ast.Subscript) and isinstance(node.value, ast.Name) and node.value.id == "_globals"
        and isinstance(node.slice, ast.Constant) and isinstance(node.slice.value, str)
    }


def test_every_template_compiles():
    problems, checked = check_all(build_catalog())

    assert not problems, problems
    assert checked == len(list(TEMPLATES.rglob("*.jx")))


def test_every_name_a_template_reads_is_defined(app):
    catalog = build_catalog()
    catalog.compile()
    with app.test_request_context("/"):
        known = {*template_globals(), *catalog.globals, "assets"}

    modules = sorted((COMPILED / TEMPLATES.name).rglob("*.py"))
    unknown = {
        path.relative_to(COMPILED).as_posix(): missing
        for path in modules
        if (missing := _required_globals(ast.parse(path.read_bytes())) - known)
    }

    assert len(modules) >= len(list(TEMPLATES.rglob("*.jx")))
    assert not unknown, f"not a prop, a `set` or a global: {unknown}"
