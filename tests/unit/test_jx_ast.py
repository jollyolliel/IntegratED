"""scripts/jx_ast.py, held to jx's own compiler: the same components and imports, at the same places."""

from __future__ import annotations

from pathlib import Path

import pytest
from jx.tools import parse_source

from scripts.jx_ast import AttrKind, Block, Component, JxSyntaxError, Raw, parse, walk

pytestmark = pytest.mark.unit

ROOT = Path(__file__).resolve().parents[2]
TEMPLATES = ROOT / "templates"


def _components(source: str, name: str = "x.jx") -> list[Component]:
    return [node for node in walk(parse(source, name)) if isinstance(node, Component)]


@pytest.mark.parametrize("path", sorted(TEMPLATES.rglob("*.jx")), ids=lambda path: path.relative_to(TEMPLATES).as_posix())
def test_it_finds_what_the_compiler_finds(path):
    source = path.read_text(encoding="utf-8")
    name = path.relative_to(TEMPLATES).as_posix()
    document = parse(source, name)

    # The compiler reports only the tags it is asked about.
    compiled = parse_source(name, source, [item.alias for item in document.imports])

    assert compiled["errors"] == []
    assert [(item.path, item.alias) for item in document.imports] == [
        (item["path"], item["name"]) for item in compiled["imports"]
    ]
    assert [(node.name, node.span.start, node.span.line) for node in _components(source, name)] == [
        (tag["name"], tag["start"], tag["line"]) for tag in sorted(compiled["tags"], key=lambda tag: tag["start"])
    ]


def test_attributes_keep_their_kind_and_source():
    (card,) = _components("""<Card open tone="a > b" attrs={{ {"x": "}}"} }} />""")

    assert [(attr.name, attr.kind, attr.value) for attr in card.attrs] == [
        ("open", AttrKind.FLAG, None),
        ("tone", AttrKind.STRING, '"a > b"'),
        ("attrs", AttrKind.EXPR, """{{ {"x": "}}"} }}"""),
    ]


def test_children_nest_under_blocks_and_components():
    document = parse("{% if a %}<Card>{% fill head %}<Icon />{% endfill %}</Card>{% endif %}")

    (block,) = document.children
    assert isinstance(block, Block)
    (card,) = block.children
    assert isinstance(card, Component)
    (fill,) = card.children
    assert isinstance(fill, Block)
    assert fill.keyword == "fill"
    assert [node.name for node in fill.children if isinstance(node, Component)] == ["Icon"]


def test_raw_and_comments_hide_what_they_hold():
    source = "{% raw %}<Card>{{ x {% endraw %}{# <Card> #}"

    assert _components(source) == []
    assert isinstance(parse(source).children[0], Raw)


@pytest.mark.parametrize("source", [
    "<Card>", "</Card>", "<Card></Panel>", "{% if a %}", "{% endif %}", "{{ a", "{# a", "{% raw %}", "<Card tone=x />",
])
def test_a_malformed_source_is_refused_with_its_line(source):
    with pytest.raises(JxSyntaxError, match=r"^x\.jx:2: "):
        parse("\n" + source, "x.jx")
