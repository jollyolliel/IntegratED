"""The tree of one `.jx` file, for the scripts that read templates (lint_jx.py, jx_i18n.py).

jx's compiler reports only a file's imports and where its component tags sit (`jx.tools.parse_source`),
not their attributes, children or comments. This reads the same syntax and keeps every offset. Plain
HTML stays opaque `Text`, and a `{{ … }}` or `{% … %}` is delimited but never looked into.
tests/unit/test_jx_ast.py holds it to the compiler's own answer on every template.
"""

from __future__ import annotations

import re
from bisect import bisect_right
from dataclasses import dataclass, field
from enum import Enum


class JxSyntaxError(ValueError):
    """The source is not well-formed jx."""


@dataclass(frozen=True, slots=True)
class Span:
    """Character offsets into the source, `end` exclusive, and the 1-based line of `start`."""

    start: int
    end: int
    line: int


class AttrKind(Enum):
    FLAG = "flag"  # `disabled`
    STRING = "string"  # `x="y"`
    EXPR = "expr"  # `x={{ y }}`


@dataclass(slots=True)
class Attribute:
    name: str
    value: str | None  # as written, quotes or braces included; None for a flag
    kind: AttrKind
    span: Span


@dataclass(slots=True)
class Leaf:
    """A piece of source with nothing inside it."""

    value: str
    span: Span


class Text(Leaf):
    pass


class Expr(Leaf):
    """`{{ … }}`"""


class Stmt(Leaf):
    """A `{% … %}` that opens no block: `set`, `do`, `else`, …"""


class Comment(Leaf):
    """`{# … #}`, declarations included."""


class Raw(Leaf):
    """`{% raw %}…{% endraw %}`"""


@dataclass(slots=True)
class Block:
    """`{% if %}…{% endif %}` and every other statement with an end, `slot` and `fill` included."""

    keyword: str
    span: Span  # the opening statement
    children: list[Node] = field(default_factory=list)


@dataclass(slots=True)
class Component:
    name: str
    span: Span  # the opening tag
    attrs: list[Attribute] = field(default_factory=list)
    children: list[Node] = field(default_factory=list)


@dataclass(slots=True)
class Import:
    """`{#import "<path>" as <alias> #}`"""

    path: str
    alias: str
    span: Span


@dataclass(slots=True)
class Document:
    children: list[Node] = field(default_factory=list)
    imports: list[Import] = field(default_factory=list)


type Node = Leaf | Block | Component

BLOCKS = frozenset({"if", "for", "macro", "filter", "slot", "fill"})

QUOTED = r""""(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'"""
#: Where the next construct may start; a component's tag is TitleCase.
START_RE = re.compile(r"\{\{|\{%|\{#|</?(?=[A-Z])")
STMT_RE = re.compile(rf"\{{%[-+]?\s*(\w*)(?:{QUOTED}|(?!%\}})[^\"'])*%\}}", re.DOTALL)
END_RAW_RE = re.compile(r"\{%[-+]?\s*endraw\s*[-+]?%\}")
EXPR_PART_RE = re.compile(rf"{QUOTED}|[{{}}]", re.DOTALL)
OPEN_NAME_RE = re.compile(r"<([A-Z][\w.:$-]*)(?=[\s/>])")
CLOSE_RE = re.compile(r"</([A-Z][\w.:$-]*)\s*>")
ATTR_NAME_RE = re.compile(r"[A-Za-z:@$_][\w@:$.-]*")
QUOTED_RE = re.compile(QUOTED, re.DOTALL)
SPACE_RE = re.compile(r"\s*")
IMPORT_RE = re.compile(r"""\{#-?\s*import\s+["']([^"']+)["']\s+as\s+(\w+)\s*-?#\}""")


class _Parser:
    def __init__(self, source: str, name: str) -> None:
        self.source = source
        self.name = name
        self.line_starts = [0, *(match.end() for match in re.finditer("\n", source))]

    def span(self, start: int, end: int) -> Span:
        return Span(start, end, bisect_right(self.line_starts, start))

    def fail(self, offset: int, message: str) -> JxSyntaxError:
        return JxSyntaxError(f"{self.name}:{self.span(offset, offset).line}: {message}")

    def skip_space(self, pos: int) -> int:
        match = SPACE_RE.match(self.source, pos)
        return match.end() if match else pos

    def expr_end(self, start: int) -> int:
        """Just past the `}}` that closes the `{{` at `start`, past any dict or string inside it."""
        depth = 0
        pos = start + 2
        while (match := EXPR_PART_RE.search(self.source, pos)) is not None:
            pos = match.end()
            if match.group() == "{":
                depth += 1
            elif match.group() == "}":
                if depth == 0 and self.source.startswith("}", pos):
                    return pos + 1
                depth -= 1
        raise self.fail(start, "unclosed {{")

    def attributes(self, tag: str, start: int, pos: int) -> tuple[list[Attribute], bool, int]:
        """(attributes, self-closing, just past the `>`) of the tag at `start`, its name ending at `pos`."""
        attrs: list[Attribute] = []
        while True:
            pos = self.skip_space(pos)
            if self.source.startswith("/>", pos):
                return attrs, True, pos + 2
            if self.source.startswith(">", pos):
                return attrs, False, pos + 1
            if self.source.startswith("{#", pos):
                close = self.source.find("#}", pos)
                if close == -1:
                    raise self.fail(pos, "unclosed {#")
                pos = close + 2
                continue
            name = ATTR_NAME_RE.match(self.source, pos)
            if name is None:
                raise self.fail(start, f"malformed <{tag}>")
            first, pos = pos, name.end()
            equals = self.skip_space(pos)
            if not self.source.startswith("=", equals):
                attrs.append(Attribute(name.group(), None, AttrKind.FLAG, self.span(first, pos)))
                continue
            value = self.skip_space(equals + 1)
            if self.source.startswith("{{", value):
                pos, kind = self.expr_end(value), AttrKind.EXPR
            elif quoted := QUOTED_RE.match(self.source, value):
                pos, kind = quoted.end(), AttrKind.STRING
            else:
                raise self.fail(value, f"{name.group()} on <{tag}> must be quoted or {{{{ … }}}}")
            attrs.append(Attribute(name.group(), self.source[value:pos], kind, self.span(first, pos)))

    def parse(self) -> Document:
        source = self.source
        document = Document()
        stack: list[Document | Block | Component] = [document]
        pos = text = 0

        def close(kind: type, label: str, offset: int) -> None:
            node = stack[-1]
            opened = node.keyword if isinstance(node, Block) else node.name if isinstance(node, Component) else None
            if not isinstance(node, kind) or opened != label:
                raise self.fail(offset, f"unexpected end of {label}")
            stack.pop()

        while (match := START_RE.search(source, pos)) is not None:
            start = match.start()
            opener = match.group()
            node: Node | None = None
            closes: tuple[type, str] | None = None
            opens = False
            if opener == "{{":
                end = self.expr_end(start)
                node = Expr(source[start:end], self.span(start, end))
            elif opener == "{#":
                end = source.find("#}", start) + 2
                if end == 1:
                    raise self.fail(start, "unclosed {#")
                node = Comment(source[start:end], self.span(start, end))
                if declared := IMPORT_RE.fullmatch(node.value):
                    document.imports.append(Import(declared.group(1), declared.group(2), node.span))
            elif opener == "{%":
                statement = STMT_RE.match(source, start)
                if statement is None:
                    raise self.fail(start, "unclosed {%")
                end, keyword = statement.end(), statement.group(1)
                if keyword == "raw":
                    raw_end = END_RAW_RE.search(source, end)
                    if raw_end is None:
                        raise self.fail(start, "unclosed {% raw %}")
                    end = raw_end.end()
                    node = Raw(source[start:end], self.span(start, end))
                elif keyword in BLOCKS:
                    node, opens = Block(keyword, self.span(start, end)), True
                elif keyword.startswith("end"):
                    closes = Block, keyword.removeprefix("end")
                else:
                    node = Stmt(source[start:end], self.span(start, end))
            elif opener == "</":
                tag = CLOSE_RE.match(source, start)
                if tag is None:
                    pos = start + 1
                    continue
                end, closes = tag.end(), (Component, tag.group(1))
            else:
                tag = OPEN_NAME_RE.match(source, start)
                if tag is None:
                    pos = start + 1
                    continue
                attrs, self_closing, end = self.attributes(tag.group(1), start, tag.end())
                node, opens = Component(tag.group(1), self.span(start, end), attrs), not self_closing

            if text < start:
                stack[-1].children.append(Text(source[text:start], self.span(text, start)))
            if closes is not None:
                close(*closes, start)
            if node is not None:
                stack[-1].children.append(node)
                if opens and isinstance(node, (Block, Component)):
                    stack.append(node)
            pos = text = end

        if text < len(source):
            stack[-1].children.append(Text(source[text:], self.span(text, len(source))))
        unclosed = stack[-1]
        if not isinstance(unclosed, Document):
            label = f"<{unclosed.name}>" if isinstance(unclosed, Component) else f"{{% {unclosed.keyword} %}}"
            raise self.fail(unclosed.span.start, f"unclosed {label}")
        return document


def parse(source: str, name: str = "<string>") -> Document:
    """The tree of `source`; `name` is what a `JxSyntaxError` calls the file."""
    return _Parser(source, name).parse()


def walk(document: Document) -> list[Node]:
    """Every node of the tree in source order, parents first."""
    found: list[Node] = []

    def visit(node: Node) -> None:
        found.append(node)
        if isinstance(node, (Block, Component)):
            for child in node.children:
                visit(child)

    for child in document.children:
        visit(child)
    return found
