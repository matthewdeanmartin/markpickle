"""The goal of the library: data that comes from JSON survives a trip through markdown, at any nesting."""

from __future__ import annotations

import datetime
import decimal
import io
import json
import uuid
from typing import Any

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

import markpickle
from markpickle import Config, dumps, loads

NOT_TEXT = {"true", "false", "none", "nil", "nan", "inf", "infinity"}
# Words, because markdown in a string is markdown, and text that looks like a number becomes one.
words = st.from_regex(r"[a-z]{1,8}( [a-z]{1,8}){0,2}", fullmatch=True).filter(lambda text: text not in NOT_TEXT)
cell_text = st.lists(st.sampled_from(["a", "b", "|", "\\", "*", "_", "`", "#", "-", " "]), min_size=1, max_size=8).map(
    lambda parts: "x" + "".join(parts) + "x"
)
scalars = st.one_of(
    words, st.integers(), st.booleans(), st.none(), st.floats(allow_nan=False, allow_infinity=False), st.dates()
)


def has_same_keys(rows: Any) -> bool:
    """Rows of a table all get the same keys, so rows with different keys come back with blanks"""
    if not all(isinstance(row, dict) for row in rows):
        return True
    return len({frozenset(row) for row in rows}) == 1


def json_data(depth: int = 4) -> st.SearchStrategy[Any]:
    """Scalars, lists and dicts, where dicts are nested no deeper than there are header levels"""
    if depth == 0:
        return scalars
    children = json_data(depth - 1)
    return st.one_of(
        scalars,
        st.lists(children, min_size=1, max_size=4).filter(has_same_keys),
        st.dictionaries(words, children, min_size=1, max_size=4),
    )


@given(
    st.one_of(
        st.lists(json_data(3), min_size=1, max_size=4).filter(has_same_keys),
        st.dictionaries(words, json_data(), min_size=1, max_size=4),
    )
)
@settings(max_examples=400, deadline=None)
def test_nested_data_round_trips(data: Any) -> None:
    assert loads(dumps(data)) == data


@given(st.lists(st.fixed_dictionaries({"k|1": cell_text, "k2": cell_text}), min_size=1, max_size=4))
@settings(deadline=None)
def test_table_cells_round_trip(data: Any) -> None:
    markdown = dumps(data)
    assert markdown.startswith("|")
    assert loads(markdown) == data


@pytest.mark.parametrize(
    ("data", "markdown"),
    [
        ({"a": {"b": 1}}, "# a\n\n## b\n\n1\n"),
        ({"a": {"b": {"c": 1}}}, "# a\n\n## b\n\n### c\n\n1\n"),
        ({"a": [1, 2], "b": 3}, "# a\n\n- 1\n- 2\n\n# b\n\n3\n"),
        ([[1, 2], [3, 4]], "- - 1\n  - 2\n- - 3\n  - 4\n"),
        ([1, [2, 3], [4]], "- 1\n  - 2\n  - 3\n- - 4\n"),
        ([1, {"a": 2}], "- 1\n- # a\n\n  2\n"),
        ([{"a": [1, 2]}, {"b": 3}], "- # a\n\n  - 1\n  - 2\n- # b\n\n  3\n"),
        ([[{"a": 1}], [{"a": 2}]], "- | a |\n  | - |\n  | 1 |\n- | a |\n  | - |\n  | 2 |\n"),
        ([{"a": "one\ntwo"}], "- # a\n\n  one\n  two\n"),
        (["one\ntwo", "three"], "- one\n  two\n- three\n"),
        ([b"abc"], "- ![bytes](data:image/png;base64,YWJj)\n"),
        ([{"a": b"abc"}], "- # a\n\n  ![bytes](data:image/png;base64,YWJj)\n"),
        ([{"a": "", "b": "-"}], "| a | b |\n| - | - |\n|   | - |\n"),
        ({"a": "x|y|z"}, "# a\n\nx|y|z\n"),
        (datetime.datetime(2024, 1, 2, 3, 4, 5), "2024-01-02 03:04:05"),
        (
            [{"at": datetime.datetime(2024, 1, 2, 3, 4, 5)}],
            "| at                  |\n| ------------------- |\n| 2024-01-02 03:04:05 |\n",
        ),
    ],
)
def test_shapes(data: Any, markdown: str) -> None:
    assert dumps(data) == markdown
    assert loads(markdown) == data


def test_table_rows_with_reordered_keys_keep_their_values() -> None:
    """Issue 26"""
    data = [{"a": 1, "b": 2}, {"b": 3, "a": 4}]
    assert dumps(data) == "| a | b |\n| - | - |\n| 1 | 2 |\n| 4 | 3 |\n"
    assert loads(dumps(data)) == data


def test_table_rows_with_different_keys_get_blank_cells() -> None:
    """Issue 26"""
    assert loads(dumps([{"a": 1}, {"a": 2, "b": 3}])) == [{"a": 1, "b": ""}, {"a": 2, "b": 3}]


def test_markdown_to_json_with_dates() -> None:
    """Issue 24"""
    markdown = "# due\n\n2024-02-29\n\n# count\n\n2\n"
    assert json.loads(markpickle.convert_markdown_to_json(markdown)) == {"due": "2024-02-29", "count": 2}


def test_dicts_deeper_than_headers_are_refused() -> None:
    data: Any = 1
    for _ in range(6):
        data = {"a": data}
    assert loads(dumps(data)) == data
    with pytest.raises(ValueError, match="6 levels"):
        dumps({"a": data})


def test_tuples() -> None:
    as_tuples = Config(ordered_list_as_tuple=True)
    data = {"a": (1, ("b", (2, 3)), [4, (5,)]), "c": tuple(range(12))}
    assert dumps((1, 2)) == "1. 1\n2. 2\n"
    assert loads(dumps((1, 2))) == [1, 2]
    assert loads(dumps(data), as_tuples) == data
    assert dumps((1, 2), Config(serialize_tuples_as_ordered_lists=False)) == "- 1\n- 2\n"


def test_opt_in_scalars() -> None:
    config = Config(infer_uuid_types=True, infer_complex_types=True, infer_decimal_types=True)
    data = [uuid.UUID("550e8400-e29b-41d4-a716-446655440000"), 3 + 4j, -2j, decimal.Decimal("1.50"), "j", "infj"]
    for value in data:
        assert loads(dumps(value), config) == value
    assert loads(dumps({"a": data}), config) == {"a": data}
    assert str(loads("1.50", config)) == "1.50"
    assert loads(dumps(data[0])) == str(data[0])


def test_custom_date_formats_are_recognized() -> None:
    config = Config(serialize_date_format="%d/%m/%Y", serialized_datetime_format="%d/%m/%Y %H:%M:%S")
    for value in (datetime.date(2024, 1, 15), datetime.datetime(2024, 1, 15, 1, 2, 3)):
        assert loads(dumps(value, config), config) == value


def test_formatting_as_unicode_round_trips() -> None:
    config = Config(preserve_formatting_as_unicode=True)
    markdown = "# a\n\nsome **bold** and *slanted* `code`\n\n# b\n\n- **x** y\n\n# c\n| k     |\n| ----- |\n| **z** |\n"
    data = loads(markdown, config)
    assert "**" not in str(data)
    assert dumps(data, config) == markdown


def test_dump_all_separates_scalars() -> None:
    stream = io.StringIO()
    markpickle.dump_all(["a", 1, [2]], stream)
    assert list(markpickle.loads_all(stream.getvalue())) == ["a", 1, [2]]


def test_text_around_a_table_or_image_is_kept() -> None:
    assert loads("# a\n\nbefore\n\n| b |\n| - |\n| 1 |\n\nafter\n") == {"a": ("before", [{"b": 1}], "after")}
    assert loads("before\n\n![x](data:image/png;base64,YWJj)\n") == ("before", b"abc")


def test_formatted_table_cells_keep_their_markdown() -> None:
    assert loads("| `a` |\n| - |\n| **b** |\n") == [{"`a`": "**b**"}]


def test_tabulate_style() -> None:
    config = Config(serialize_child_dict_as_table=True, serialize_tables_tabulate_style=True)
    data = {"a": {"name": "Ada", "age": 36}, "b": 1}
    assert loads(dumps(data, config)) == {"a": [{"name": "Ada", "age": 36}], "b": 1}


def test_tables_as_lists_can_be_set_in_the_constructor() -> None:
    assert loads("| a |\n| - |\n| 1 |\n", Config(tables_become_list_of_lists=True)) == [["a"], ["1"]]


def test_dicts_in_lists_can_avoid_tables() -> None:
    config = Config(serialize_list_of_dicts_as_table=False)
    data = [{"a": 1, "b": 2}, {"a": 3}]
    assert "|" not in dumps(data, config)
    assert loads(dumps(data, config)) == data
