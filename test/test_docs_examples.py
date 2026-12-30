"""Run the examples in the docs, and compare them with the results in their comments."""

from __future__ import annotations

import ast
import datetime
import decimal
import re
import uuid
from pathlib import Path
from typing import Any

import pytest

import markpickle

DOCS = Path(__file__).resolve().parents[1] / "docs"
CASES = [
    pytest.param(match.group(1), id=f"{name}:{text[: match.start()].count(chr(10)) + 1}")
    for name in ("examples.md", "configuration.md", "limitations.md", "getting_started.md")
    for text in [(DOCS / name).read_text(encoding="utf-8")]
    for match in re.finditer(r"^```python\n(.*?)^```", text, re.S | re.M)
    # Those that need files, or variables that the text doesn't define
    if "open(" not in match.group(1) and "formatted_string" not in match.group(1)
]


def expected_comment(lines: list[str], node: ast.stmt) -> str:
    """The comment after a statement: on the same line, or else on the lines below it"""
    assert node.end_lineno is not None
    # Offsets of ast are in bytes
    rest = lines[node.end_lineno - 1].encode()[node.end_col_offset :].decode().strip()
    if rest.startswith("#"):
        return rest[2:].strip()
    comment = []
    for line in lines[node.end_lineno :]:
        if not line.startswith("#"):
            break
        comment.append(line[2:])
    return "\n".join(comment).strip()


@pytest.mark.parametrize("code", CASES)
def test_example(code: str) -> None:
    names: dict[str, Any] = {
        "markpickle": markpickle,
        "Config": markpickle.Config,
        "config": None,
        "datetime": datetime,
        "uuid": uuid,
        "Decimal": decimal.Decimal,
        "__name__": "example",
    }
    lines = code.splitlines()
    for node in ast.parse(code).body:
        source = ast.get_source_segment(code, node)
        assert source
        if not isinstance(node, ast.Expr):
            exec(compile(ast.Module([node], []), "example", "exec", dont_inherit=True), names)  # noqa: S102
            continue
        result = eval(source, names)  # noqa: S307
        comment = expected_comment(lines, node)
        if not comment or (isinstance(result, str) and result.strip() == comment):
            continue
        # A remark may follow the value
        expected = comment
        for value in (comment, re.split(r"  (?=\S)| \((?:int|str|bool|string)", comment)[0]):
            try:
                expected = eval(value, names)  # noqa: S307
                break
            except (SyntaxError, NameError, TypeError):
                continue
        assert result == expected, source
