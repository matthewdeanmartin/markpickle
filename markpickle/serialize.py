"""
serialize.py

This module provides functions to serialize many Python types to Markdown.
"""

from __future__ import annotations

import datetime
import decimal
import io
import logging
import textwrap
import uuid
from typing import Any, Callable, TextIO, cast

from markpickle import python_to_tables, simplify_types, third_party_tables
from markpickle.binary_streams import bytes_to_markdown
from markpickle.config_class import Config
from markpickle.mypy_types import DictTypes, SerializableTypes
from markpickle.unicode_text import unicode_to_markdown

SCALARS = (str, int, float, bool, datetime.date, complex, decimal.Decimal, uuid.UUID)
CONTAINERS = (dict, list, set, frozenset, tuple)
DEEPEST_HEADER = 6


def dumps_all(
    value: list[SerializableTypes],
    config: Config | None = None,
    default: Callable[[object], str] | None = None,
) -> str:
    """Iterate value and serialize documents with horizontal lines between documents"""
    if default and config:
        config.default = default
    if default and not config:
        config = Config()
        config.default = default

    builder = io.StringIO()
    for docs, document in enumerate(value):
        if docs > 0:
            builder.write("\n---\n\n")
        builder.write(dumps(document, config, default))

    builder.seek(0)
    return builder.read()


def dumps(
    value: SerializableTypes,
    config: Config | None = None,
    default: Callable[[object], str] | None = None,
) -> str:
    """
    Serialize basic Python types to a string of Markdown.

    Args:
        value: The value to be serialized.
        default: A function to handle otherwise unserializable types.
        config: Optional configuration object.

    Returns:
        A string containing the serialized Markdown.

    >>> dumps([1,2])
    '- 1\\n- 2\\n'
    """
    if default and config:
        config.default = default
    if default and not config:
        config = Config()
        config.default = default

    if unsafe_falsy_type(value):
        logging.warning("Unsafe falsy types, round tripping won't be possible")
    if unsafe_scalar_type(value):
        logging.warning("Unsafe non-string types, round tripping won't be possible")

    # Top-level None serializes to empty string (not round-trippable, but consistent)
    if value is None:
        return ""

    if not config:
        config = Config()
    builder = io.StringIO()
    dump(value, builder, config=config, default=default)

    builder.seek(0)
    result = builder.read()

    # results in a copy! ugh!
    if config.serialize_force_final_newline and not result.endswith("\n"):
        # add missing single final new line
        result += "\n"
    while result.endswith("\n\n"):
        # remove extras down to one
        if result.endswith("\n"):
            result = result[0:-1]

    return result


def dump_all(
    value: list[SerializableTypes],
    stream: io.IOBase | TextIO,
    config: Config | None = None,
    default: Callable[[object], str] | None = None,
) -> None:
    """Iterate value and serialize documents with horizontal lines between documents"""
    if default and config:
        config.default = default
    if default and not config:
        config = Config()
        config.default = default
    for docs, document in enumerate(value):
        if docs > 0:
            stream.write("---\n\n")
        builder = io.StringIO()
        dump(document, builder, config, default)
        text = builder.getvalue()
        if docs < len(value) - 1 and not text.endswith("\n"):
            # Otherwise the separator would be part of the text
            text += "\n"
        stream.write(text)


def render_scalar(
    builder: io.IOBase | TextIO,
    value: SerializableTypes,
    config: Config,
    _indent: int = 0,
    _header_level: int = 1,
) -> None:
    """Render a scalar value to Markdown"""
    if isinstance(value, str) and config.preserve_formatting_as_unicode:
        builder.write(unicode_to_markdown(value))
    elif isinstance(value, (str, int, float, bool)):
        builder.write(str(value))
    elif isinstance(value, datetime.datetime):
        # Must check datetime before date: datetime is a subclass of date
        try:
            builder.write(value.strftime(config.serialized_datetime_format))
        except UnicodeEncodeError:
            builder.write(str(config.serialized_datetime_format))
    elif isinstance(value, datetime.date):
        try:
            builder.write(value.strftime(config.serialize_date_format))
        except UnicodeEncodeError:
            builder.write(str(config.serialize_date_format))
    elif value is None:
        builder.write(config.none_string)
    elif isinstance(value, bytes):
        builder.write(bytes_to_markdown(None, value, config))
    elif config.default:
        # fall back to user preferred, e.g. str()
        builder.write(config.default(value))
    elif isinstance(value, (complex, decimal.Decimal, uuid.UUID)):
        builder.write(str(value))
    else:
        raise NotImplementedError(f"Unknown scalar type: {type(value)}")


def dump(
    value: SerializableTypes,
    stream: io.IOBase | TextIO,
    config: Config | None = None,
    default: Callable[[object], str] | None = None,
) -> None:
    """
    Serialize basic Python types to Markdown in a file-like object.

    Args:
        value: The value to be serialized.
        stream: The file-like object to write the serialized Markdown to.
        config: Optional configuration object.

    >>> import io
    >>> string_builder = io.StringIO()
    >>> dump([1,2], stream=string_builder)
    >>> _ = string_builder.seek(0)
    >>> string_builder.read()
    '- 1\\n- 2\\n'
    """
    if not config:
        config = Config()
    # TODO: support formatting when stream can't go backwards- seek(0)
    builder = stream
    header_level = 1

    outtermost_type = type(value).__qualname__

    # mypy doesn't use info from the hadattr check.
    # dataclasses gained __getstate__ in 3.11; fall back to dataclasses.asdict on older Python.
    import dataclasses as _dc

    if isinstance(value, SCALARS):
        # Some of these have a __getstate__, but the state is not what we want to write.
        pass
    elif _dc.is_dataclass(value) and not isinstance(value, type):
        state: Any = cast(Any, value).__getstate__() if hasattr(value, "__getstate__") else _dc.asdict(value)
        if state:
            value = state
            if isinstance(value, dict) and config.serialize_include_python_type:
                value["python_type"] = outtermost_type
    elif hasattr(value, "__getstate__") and cast(Any, value).__getstate__():
        value = cast(Any, value).__getstate__()
        if isinstance(value, dict) and config.serialize_include_python_type:
            value["python_type"] = outtermost_type

    if isinstance(value, list):
        render_list(builder, cast(list[SerializableTypes], value), config)
    elif isinstance(value, tuple):
        builder.write(_list_text(value, config))
    elif isinstance(value, dict):
        render_dict(builder, value, config, indent=0, header_level=header_level)
    elif isinstance(value, SCALARS):
        render_scalar(builder, value, config)
    elif simplify_types.can_class_to_dict(value):
        candidate_dict = cast(Any, simplify_types.class_to_dict(value))
        render_dict(builder, candidate_dict, config, indent=0, header_level=header_level)
    elif default or config.default:
        builder.write(cast(Callable[[object], str], default or config.default)(value))
    elif isinstance(value, (bytes,)):
        image_text = bytes_to_markdown("bytes", value, config)
        builder.write(image_text)
    elif value is None:
        render_scalar(builder, value, config)
    else:
        raise NotImplementedError(f"Can't dump type of {type(value)} with value of {value}")


def _scalar_text(value: Any, config: Config) -> str:
    """Render a scalar to a string"""
    builder = io.StringIO()
    render_scalar(builder, value, config)
    return builder.getvalue()


def is_flat_dict(value: dict[str, Any]) -> bool:
    """
    True if every value is a scalar.

    >>> is_flat_dict({"a": 1})
    True
    >>> is_flat_dict({"a": [1]})
    False
    """
    return not any(isinstance(item, CONTAINERS) for item in value.values())


def _fits_in_table(rows: Any, config: Config) -> bool:
    """True if rows are dicts that a table can hold: flat, and without bytes or line breaks"""
    if not isinstance(rows, list) or not rows:
        return False
    for row in rows:
        if not isinstance(row, dict) or not row or not is_flat_dict(row):
            return False
        if any(isinstance(value, bytes) for value in row.values()):
            return False
        if any("\n" in text for text in (*map(str, row), *(_scalar_text(value, config) for value in row.values()))):
            return False
    return True


def _table_text(rows: list[DictTypes], config: Config) -> str:
    """Render a table to a string"""
    builder = io.StringIO()
    python_to_tables.list_of_dict_to_markdown(builder, rows, formatter=lambda value: _scalar_text(value, config))
    return builder.getvalue()


def _child_dict_table_text(value: DictTypes, config: Config) -> str:
    """Render a flat dict to a one-row table"""
    if config.serialize_tables_tabulate_style:
        # pylint: disable=broad-exception-caught
        try:
            return textwrap.indent(third_party_tables.to_table_tablulate_style(value), prefix=" ")
        except Exception as ex:
            logging.warning(f"Tabulate can't handle it, using the built-in table: {ex}")
    return _table_text([value], config)


def render_dict(
    builder: io.IOBase | TextIO, value: DictTypes, config: Config, indent: int = 0, header_level: int = 1
) -> int:
    """Convert a Python dictionary to Markdown.

    Args:
        builder: The file-like object to write the Markdown to.
        value: The dictionary to be converted.
        config: Configuration object.
        indent: The current indentation level.
        header_level: The current header level.

    Returns:
        The current indentation level.
    """
    if not value:
        # Nothing to write.
        return indent

    if not config.serialize_headers_are_dict_keys or indent:
        builder.write(textwrap.indent(_bullet_dict_text(value, config), "  " * indent))
        return indent

    if header_level > DEEPEST_HEADER:
        raise ValueError(f"Markdown has {DEEPEST_HEADER} levels of headers, this dictionary is nested deeper")

    for key, item in value.items():
        builder.write(f"{'#' * header_level} {key}\n")
        if config.serialize_list_of_dicts_as_table and _fits_in_table(item, config):
            builder.write(_table_text(cast(list[DictTypes], item), config))
            continue
        builder.write("\n")
        if isinstance(item, (list, tuple)):
            if item:
                builder.write(_list_text(item, config) + "\n")
        elif isinstance(item, dict):
            if config.serialize_child_dict_as_table and _fits_in_table([item], config):
                builder.write(_child_dict_table_text(item, config) + "\n")
            else:
                render_dict(builder, item, config, header_level=header_level + 1)
        else:
            builder.write(f"{_scalar_text(item, config)}\n\n")

    return indent


def _bullet_dict_text(value: DictTypes, config: Config) -> str:
    """Render a dict as `- key : value`. This is ad hoc, not a markdown standard, and doesn't load back as a dict."""
    parts: list[str] = []
    for key, item in value.items():
        if isinstance(item, dict):
            nested = _bullet_dict_text(item, config)
        elif isinstance(item, (list, tuple)):
            nested = _list_text(item, config)
        else:
            parts.append(f"{config.list_bullet_style} {key} : {_scalar_text(item, config)}\n")
            continue
        parts.append(f"{config.list_bullet_style} {key}\n" + textwrap.indent(nested, "  "))
    return "".join(parts)


def _list_text(value: list[Any] | tuple[Any, ...], config: Config) -> str:
    """Render a list or tuple to a string: a table, or bullets, or numbers."""
    if config.serialize_list_of_dicts_as_table and _fits_in_table(value, config):
        return _table_text(cast(list[DictTypes], value), config)

    ordered = isinstance(value, tuple) and config.serialize_tuples_as_ordered_lists
    parts: list[str] = []
    marker = ""
    number = 0
    # A list below a scalar is written as the sublist of that scalar's bullet. It loads the same as in a bullet
    # of its own, and is what people write.
    after_scalar = False
    for item in value:
        if isinstance(item, (dict, list, tuple)):
            if not item:
                # Markdown can't represent it.
                continue
            if isinstance(item, dict):
                builder = io.StringIO()
                render_dict(builder, item, config)
                text = builder.getvalue().rstrip("\n")
            else:
                text = _list_text(item, config).rstrip("\n")
                first_line = text.split("\n", maxsplit=1)[0]
                # A lone `-` below text would turn the text into a header
                if after_scalar and not first_line.startswith("|") and " " in first_line.strip():
                    parts.append(textwrap.indent(text, " " * (len(marker) + 1)) + "\n")
                    after_scalar = False
                    continue
            after_scalar = False
        else:
            text = _scalar_text(item, config)
            after_scalar = bool(text.strip())
        number += 1
        marker = f"{number}." if ordered else config.list_bullet_style
        parts.append(f"{marker} {textwrap.indent(text, ' ' * (len(marker) + 1)).lstrip(' ')}\n")
    return "".join(parts)


def render_list(
    builder: io.IOBase | TextIO,
    value: list[SerializableTypes],
    config: Config,
    indent: int = 0,
    _header_level: int = 1,
) -> int:
    """
    Convert a Python list to Markdown.

    Args:
        builder: The file-like object to write the Markdown to.
        value: The list to be converted.
        config: Configuration object.
        indent: The current indentation level.
        _header_level: Unused, headers in list items start over at level 1.

    Returns:
        The current indentation level.
    """
    builder.write(textwrap.indent(_list_text(value, config), "  " * indent))
    return indent


def unsafe_falsy_type(value: SerializableTypes) -> bool:
    """
    Warn the user that blank structures don't have an equivalent in Markdown.

    Args:
        value: The value to be checked.

    Returns:
        True if the value is a blank structure, otherwise False.
    """
    if value in ([], {}, (), "", "0", None):
        # falsies will not roundtrip.
        return True
    if isinstance(value, dict):
        if any(key in ([], {}, (), "", "0", None) for key in value):
            return True
        if any(dict_value in ([], {}, (), "", "0", None) for dict_value in value.values()):
            return True
    if isinstance(value, list):
        if any(list_value in ([], {}, (), "", "0", None) for list_value in value):
            return True
        for inner in value:
            if isinstance(inner, dict):
                if any(key in ([], {}, (), "", "0", None) for key in inner):
                    return True
                if any(dict_value in ([], {}, (), "", "0", None) for dict_value in inner.values()):
                    return True
    return False


def unsafe_scalar_type(value: SerializableTypes) -> bool:
    """
      Warn the user that non-string types won't round trip.

    Args:
        value: The value to be checked.

    Returns:
        True if the value is a non-string type that may not round trip, otherwise False.
    """
    if isinstance(
        value,
        (
            int,
            float,
            datetime.date,
        ),
    ):
        # we either get 0->"0" and then "0" is inferred to 0
        # and we also get "0"->"0" and then "0" is inferred to 0
        # or vica versa, for everything except strings.
        return True
    if isinstance(value, dict):
        if any(
            isinstance(
                key,
                (
                    int,
                    float,
                    datetime.date,
                ),
            )
            for key in value
        ):
            return True
        if any(
            isinstance(
                dict_value,
                (
                    int,
                    float,
                    datetime.date,
                ),
            )
            for dict_value in value.values()
        ):
            return True
    if isinstance(value, list) and any(  # noqa: SIM103
        isinstance(
            list_value,
            (
                int,
                float,
                datetime.date,
            ),
        )
        for list_value in value
    ):
        return True
    return False
