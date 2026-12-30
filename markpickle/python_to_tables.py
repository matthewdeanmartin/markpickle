"""
Function created with help of ChatGPT
"""

from __future__ import annotations

import io
import re
from typing import Any, Callable, TextIO, cast

from markpickle.mypy_types import ColumnsValuesTableType, DictTypes, ListTypes

CellFormatter = Callable[[Any], str]

# A backslash only needs escaping where a reader would take it for an escape.
_ESCAPABLE = re.compile(r"\\(?=[!-/:-@\[-`{-~]|$)")
_ESCAPED = re.compile(r"\\([!-/:-@\[-`{-~])")
_SEPARATOR_CELL = re.compile(r":?-+:?")


def escape_cell(text: str) -> str:
    """
    Make text safe to put in a table cell.

    >>> print(escape_cell("a|b"))
    a\\|b
    """
    text = _ESCAPABLE.sub(r"\\\\", text).replace("|", r"\|")
    return text.replace("\r\n", "<br>").replace("\n", "<br>")


def split_row(row: str) -> list[str]:
    """
    Split a table row on the pipes that are not escaped, and unescape the cells.

    >>> split_row("| a | b |")
    ['a', 'b']
    """
    cells = [""]
    position = 0
    row = row.strip()
    while position < len(row):
        character = row[position]
        if character == "\\" and position + 1 < len(row):
            cells[-1] += row[position : position + 2]
            position += 2
            continue
        if character == "|":
            cells.append("")
        else:
            cells[-1] += character
        position += 1
    if len(cells) > 1 and not cells[0].strip():
        cells = cells[1:]
    if len(cells) > 1 and not cells[-1].strip():
        cells = cells[:-1]
    return [_ESCAPED.sub(r"\1", cell.strip()) for cell in cells]


def _is_separator(row: str) -> bool:
    """True for the row of dashes below the headings"""
    return "|" in row and all(_SEPARATOR_CELL.fullmatch(cell.replace(" ", "")) for cell in split_row(row))


def is_table(text: str) -> bool:
    """
    True if text is a heading row followed by a separator row.

    >>> is_table("| a |\\n| - |\\n| 1 |")
    True
    >>> is_table("a|b|c")
    False
    """
    rows = text.strip().split("\n", 2)
    return len(rows) > 1 and "|" in rows[0] and _is_separator(rows[1])


def parse_table_rows(md_table: str) -> list[list[str]]:
    """Cells of the heading row and the data rows"""
    rows = [row for row in md_table.strip().split("\n") if row.strip()]
    if len(rows) > 1 and _is_separator(rows[1]):
        del rows[1]
    return [split_row(row) for row in rows]


def _column_widths(data: list[DictTypes], formatter: CellFormatter) -> dict[str, int]:
    """Width of every column found in any row, in order of first appearance"""
    column_widths: dict[str, int] = {}
    for datum in data:
        for key, value in datum.items():
            width = max(1, len(escape_cell(str(key))), len(escape_cell(formatter(value))))
            column_widths[key] = max(column_widths.get(key, 0), width)
    return column_widths


def list_of_dict_to_markdown(
    builder: io.IOBase | TextIO, data: list[DictTypes], indent: int = 0, formatter: CellFormatter = str
) -> None:
    """
    Create a markdown table with a column for every key found in any row. A row without a key gets a blank cell.

    Values should be scalars, markdown has no nested tables.
    """
    column_widths = _column_widths(data, formatter)
    for row_id, datum in enumerate(data):
        builder.write(dict_to_markdown(datum, row_id == 0, column_widths, indent, formatter))


def dict_to_markdown(
    data: DictTypes,
    include_header: bool = True,
    column_widths: dict[str, int] | None = None,
    indent: int = 0,
    formatter: CellFormatter = str,
) -> str:
    """Convert dict to a table row, with the heading above it if include_header. Columns follow column_widths."""
    if indent > 1:
        raise TypeError("Formatters will remove leading space on tables.")

    if not column_widths:
        column_widths = _column_widths([data], formatter)

    def row(cells: list[str]) -> str:
        return "| " + " | ".join(cells) + " |\n"

    table = ""
    if include_header:
        table += row([escape_cell(str(key)).ljust(width) for key, width in column_widths.items()])
        table += row(["-" * width for width in column_widths.values()])
    table += row(
        [
            (escape_cell(formatter(data[key])) if key in data else "").ljust(width)
            for key, width in column_widths.items()
        ]
    )
    return table


def parse_table_to_list_of_dict(md_table: str) -> ListTypes:
    """Treat tables as list of dictionaries"""
    tuple_stuff = parse_table_to_lists(md_table)
    headers = tuple_stuff[0]
    if len(headers) != len(set(headers)):
        # There is a duplicate heading and the dicts can't be formed
        raise ValueError("Duplicate Headings detected, use the lists interface")
    rows = tuple_stuff[1:]
    dict_stuff = []
    for row in rows:
        dict_row = {}
        for column_id, column in enumerate(row):
            dict_row[headers[column_id]] = column
        dict_stuff.append(dict_row)
    # mypy complains, but list[dict[str,str]] is a subtype of ListTypes!
    return cast(ListTypes, dict_stuff)


def parse_table_to_lists(md_table: str) -> ColumnsValuesTableType:
    """
    First element is headers, subsequent elements are rows.
    """
    rows = parse_table_rows(md_table)
    table: list[tuple[str, ...] | list[Any]] = []
    for cells in rows:
        if len(cells) != len(rows[0]):
            raise ValueError(f"Row has {len(cells)} cells, but expected {len(rows[0])}")
        table.append(cells)
    return table


def parse_table(md_table: str) -> ColumnsValuesTableType:
    """
    Created by ChatGPT 3.5 Turbo model
    """
    rows = md_table.strip().split("\n")
    # Get the column names from the first row
    col_names = [cell.strip() for cell in rows[0].split("|")[1:-1]]
    num_cols = len(col_names)
    # Initialize the table data as a list of empty lists
    table_data: list[list[str]] = [[] for _ in range(num_cols)]
    # Parse the remaining rows
    for row in rows[2:]:
        # Split the row into cells
        cells = [cell.strip() for cell in row.split("|")[1:-1]]
        # Check that the row has the correct number of cells
        if len(cells) != num_cols:
            raise ValueError(f"Row has {len(cells)} cells, but expected {num_cols}")
        # Add each cell to the appropriate column in the table data
        for i, cell in enumerate(cells):
            table_data[i].append(cell)
    # Combine the column names with the table data and return the result
    return [col_names, *list(zip(*table_data, strict=False))]
