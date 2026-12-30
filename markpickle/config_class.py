"""
Config for serializing and deserializing. They need to be the same for increasing the odds of successful round tripping.
"""

from __future__ import annotations

import dataclasses
from typing import Callable


@dataclasses.dataclass
class Config:
    """Both serialization and deserialization config."""

    infer_scalar_types: bool = True
    """If true, infer scalar types from the string representation. If false, leave everything as a string"""

    true_values: list[str] = dataclasses.field(default_factory=lambda: ["True", "true"])
    """What to write when a value is True or False"""

    false_values: list[str] = dataclasses.field(default_factory=lambda: ["False", "false"])
    """What to write when a value is True or False"""

    none_values: list[str] = dataclasses.field(default_factory=lambda: ["None", "nil", "nil"])
    """What strings are recognized as None during deserialization"""

    empty_string_is: str = ""

    serialize_headers_are_dict_keys: bool = True
    """If true, use dict keys as headers when serializing a dict as a table"""

    serialize_dict_as_table: bool = False
    """If true, serialize a dict as a table if it is not a child of a dict"""

    serialize_child_dict_as_table: bool = False
    """If true, a flat dict inside a dict becomes a one-row table, which loads back as a list of one dict.
    If false, it becomes nested ATX headers, which load back as a dict. Non-flat dicts always use headers."""

    serialize_tables_tabulate_style: bool = False
    """If true, use tabulate to render tables. If false, use a custom renderer"""

    serialize_force_final_newline: bool = False
    """If true, all serializations must end in newline"""

    serialize_bytes_mime_type: str = "image/png"
    """If something reasonable, like `application/octet-stream`, some markdown parsers assume it is malicious
    and will treat the whole URL as text."""

    none_string: str = "None"
    """What to write when a value is None"""

    serialize_date_format: str = "%Y-%m-%d"
    """Strftime compatible format for dates, also used to recognize dates when loading"""

    serialized_datetime_format: str = "%Y-%m-%d %H:%M:%S"
    """Strftime compatible format for datetimes, also used to recognize datetimes when loading"""

    list_bullet_style: str = "-"
    """Specifies the bullet style to use for lists in the serialized markdown (e.g., "-", "*", "+")."""

    serialize_include_python_type: bool = False
    """Help deserializer find correct constructor"""

    serialize_images_to_pillow: bool = False

    default: Callable[[object], str] | None = None

    deserialized_add_missing_key: bool = True
    """If document has ATX headers add missing initial ATX header"""

    deserialized_missing_key_name: str = "Missing Key"
    """Add `# Missing Key` to head of document if missing."""

    # --- New in 2.0.0 ---

    serialize_tuples_as_ordered_lists: bool = True
    """If true, serialize tuples as ordered (numbered) lists. If false, serialize them like lists."""

    ordered_list_as_tuple: bool = False
    """If true, deserialize ordered (numbered) lists as tuples"""

    infer_complex_types: bool = False
    """If true, detect complex number patterns (e.g. 3+4j) during deserialization"""

    infer_decimal_types: bool = False
    """If true, parse numeric strings as Decimal instead of float"""

    infer_uuid_types: bool = False
    """If true, detect UUID patterns (8-4-4-4-12 hex) during deserialization"""

    preserve_formatting_as_unicode: bool = False
    """If true, load bold/italic/code as Unicode math symbols instead of stripping it, and dump those as markdown"""

    # --- New in 3.0.0 ---

    serialize_list_of_dicts_as_table: bool = True
    """If true, serialize a list of flat dicts as a table. If false, each dict is a list item holding ATX headers."""

    tables_become_list_of_lists: bool = False
    """If true, tables become list of tuples. If false, tables become list of dicts"""
