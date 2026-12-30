"""
String -> Python

Strings made by markpickle should pass and create a variety of simple Python types.

Arbitrary strings might not pass or may pass but create values that still have unparsed markdown in them.
"""

from __future__ import annotations

import datetime
import decimal
import io
import logging
import re
import textwrap
import urllib.parse
import uuid
from typing import Any, Generator, Optional, TextIO, cast

from markpickle import python_to_tables
from markpickle._mistune_compat import parse_markdown
from markpickle.atx_as_dictionary import parse_outermost_dict, strip_formatting
from markpickle.binary_streams import extract_bytes
from markpickle.config_class import Config
from markpickle.mypy_types import (
    DictTypes,
    ListTypes,
    MistuneTokenList,
    PossibleDictTypes,
    ScalarTypes,
    SerializableTypes,
)
from markpickle.split_file_code import is_markdown_separator
from markpickle.unicode_text import (
    markdown_inline_to_unicode,
    to_bold,
    to_italic,
    to_monospace,
)

_UUID = re.compile(r"[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}", re.IGNORECASE)
_HAS_DIGIT = re.compile(r"\d")


def loads(value: str, config: Config | None = None, object_hook=None) -> SerializableTypes:
    """
    Convert certain markdown strings into simple Python types

    >>> loads("- a\\n- b\\n - c\\n")
    ['a', 'b', 'c']
    """
    if not config:
        config = Config()
    stream = io.StringIO(value)
    return load(stream, config, object_hook)


def is_float(value: str) -> bool:
    """
    True if is parsable as a float

    >>> is_float("1")
    True

    >>> is_float("a")
    False
    """
    try:
        float(value)
        return True
    except (TypeError, ValueError):
        return False


def extract_scalar(value: str, config: Config) -> ScalarTypes:
    """
    Infer datatypes, mostly expecting Python-like string representations.

    >>> extract_scalar("1",Config())
    1
    """
    if not config.infer_scalar_types:
        # When inference is disabled, return the raw string for everything
        return value

    # Handle special cases for None, True, and False
    all_none_values = set(config.none_values) | {config.none_string}
    if value in all_none_values:
        return None
    if value in config.true_values:
        return True
    if value in config.false_values:
        return False

    if config.infer_uuid_types and _UUID.fullmatch(value):
        return uuid.UUID(value)
    if config.infer_complex_types and value.rstrip(")").endswith("j") and _HAS_DIGIT.search(value):
        try:
            return complex(value)
        except ValueError:
            pass

    # Attempt to parse as int or float
    # isnumeric() misses negative integers, so try int() first
    try:
        return int(value)
    except ValueError:
        pass
    if is_float(value):
        return decimal.Decimal(value) if config.infer_decimal_types else float(value)

    # Attempt to parse as a date or datetime
    if _HAS_DIGIT.search(value):
        try:
            return datetime.datetime.strptime(value, config.serialize_date_format).date()
        except ValueError:
            pass
        try:
            return datetime.datetime.strptime(value, config.serialized_datetime_format)
        except ValueError:
            pass

    # Return the value as a string if no other type matched
    return value


def inline_text(token: dict[str, Any], config: Config, joiner: str = " ") -> str:
    """Text of a paragraph, without its formatting or with it as Unicode symbols"""
    if not config.preserve_formatting_as_unicode:
        return strip_formatting(token, joiner)
    styles = {"strong": to_bold, "emphasis": to_italic, "codespan": to_monospace}
    parts: list[str] = []
    for child in token["children"]:
        if child["type"] == "linebreak":
            parts.append(joiner)
            continue
        text = child["text"] if "text" in child else inline_text(child, config) if "children" in child else ""
        style = styles.get(child["type"])
        parts.append(style(text) if style else text)
    return "".join(parts)


def is_data_image(token: dict[str, Any]) -> bool:
    """True for an image that carries its own bytes"""
    return token["type"] == "image" and (token.get("src") or "").startswith("data:")


def process_table(token: dict[str, Any], config: Config) -> ListTypes | None:
    """Deserialize a paragraph that holds a table, or return None if it is something else"""
    source = token.get("source", "")
    if not python_to_tables.is_table(source):
        return None
    if config.tables_become_list_of_lists:
        return cast(ListTypes, python_to_tables.parse_table_to_lists(source))

    def cell(value: str) -> ScalarTypes:
        if config.preserve_formatting_as_unicode:
            value = markdown_inline_to_unicode(value)
        return extract_scalar(value, config)

    rows = cast(list[dict[str, str]], python_to_tables.parse_table_to_list_of_dict(source))
    return cast(ListTypes, [{key: cell(value) for key, value in row.items()} for row in rows])


def process_headers(tokens: MistuneTokenList, config: Config) -> PossibleDictTypes:
    """Deserialize tokens that start with an ATX header to a dictionary"""
    # handle people skipping to ## or ###
    minimum = min(token["level"] for token in tokens if token["type"] == "heading")
    return walk_dict(parse_outermost_dict(cast(list[PossibleDictTypes], tokens), minimum), config)


def process_list(list_ast: Any, config: Config) -> ListTypes:
    """Deserialize a markdown list in AST form"""
    is_ordered = list_ast.get("ordered", False)
    current_list: list[Any] = []
    for token in list_ast["children"]:
        if token["type"] == "list_item":
            for position, child in enumerate(token["children"]):
                if child["type"] == "heading":
                    # An item with headers is a dictionary
                    current_list.append(process_headers(token["children"][position:], config))
                    break
                if child["type"] in ("block_text", "paragraph"):
                    block_text = child
                    table = process_table(block_text, config)
                    if table is not None:
                        current_list.append(table)
                    elif block_text["children"][0]["type"] == "text":
                        # This fails if not all text!
                        current_value = inline_text(block_text, config, ",")
                        scalar = extract_scalar(current_value, config)
                        current_list.append(scalar)
                    elif block_text["children"][0]["type"] == "link":
                        # Doesn't handle title or text
                        url = urllib.parse.urlparse(block_text["children"][0]["link"])
                        # HACK: Turn off type checking
                        current_list.append(cast(Any, url))
                    elif block_text["children"][0]["type"] in ("strong", "emphasis", "codespan"):
                        # Bold/italic/code-wrapped list items — strip formatting
                        current_value = inline_text(block_text, config, " ")
                        scalar = extract_scalar(current_value, config)
                        current_list.append(scalar)
                    elif is_data_image(block_text["children"][0]):
                        current_list.append(extract_bytes(block_text["children"][0]["src"], config))
                    else:
                        raise NotImplementedError(block_text["children"])
                elif child["type"] == "list":
                    current_list.append(process_list(child, config))
                elif child["type"] == "block_code":
                    current_list.append(child["text"])
                else:
                    raise NotImplementedError(child["type"])
        else:
            raise NotImplementedError()
    if is_ordered and config.ordered_list_as_tuple:
        return cast(ListTypes, tuple(current_list))
    return cast(ListTypes, current_list)


def load_all(value: TextIO, config: Config | None = None, object_hook=None) -> Generator[SerializableTypes]:
    """Load multiple documents from a single stream"""
    part = io.StringIO()
    has_data = True
    last_row_is_blank = False
    while True:
        line = value.readline()
        if line is None or line == "":
            break
        if is_markdown_separator(line, last_row_is_blank) and not has_data:
            last_row_is_blank = False
            continue
        if is_markdown_separator(line, last_row_is_blank):
            part.seek(0)
            yield load(part, config, object_hook)
            has_data = False
            part = io.StringIO()
            last_row_is_blank = False
            continue
        part.write(line)
        has_data = True
        last_row_is_blank = line == "\n"
    # last part
    if has_data:
        part.seek(0)
        yield load(part, config, object_hook)


def loads_all(value: str, config: Config | None = None, object_hook=None) -> Generator[SerializableTypes]:
    """Load multiple documents from a single string"""
    yield from load_all(io.StringIO(value), config, object_hook)


def process_list_of_tokens(list_of_tokens: MistuneTokenList, config: Config) -> SerializableTypes | None:
    """Process a list of tokens to lists and scalars and so on."""
    # Tokens that are not ATX-dict-like headers
    return_value: SerializableTypes | None = None

    accumulate_a_tuple: list[SerializableTypes] = []
    for original in list_of_tokens:
        # block_text is what a paragraph is called in a list without blank lines
        token: dict[str, Any] = {**original, "type": "paragraph"} if original["type"] == "block_text" else original
        if token["type"] == "newline":
            # Whitespace, no impact on datatype
            continue

        table = process_table(token, config) if token["type"] == "paragraph" else None
        if table is not None:
            accumulate_a_tuple.append(cast(SerializableTypes, table))
            continue

        if token["type"] == "list":
            # Dict value of type list
            if token["children"][0]["type"] == "text":
                list_contents_as_text = cast(Optional[ListTypes], strip_formatting(token, ","))
                accumulate_a_tuple.append(list_contents_as_text)
            elif token["children"][0]["type"] == "list_item":
                sublist = process_list(token, config)
                accumulate_a_tuple.append(sublist)
            else:
                raise NotImplementedError()

        elif (
            token["type"] == "paragraph"
            and token.get("children")
            and len(token["children"]) == 1
            and token["children"][0]["type"] in ("text", "image")
        ):
            if token["children"][0]["type"] == "image":
                accumulate_a_tuple.append(extract_bytes(token["children"][0]["src"], config))
                continue

            # Root scalar
            current_text_value: str = token["children"][0]["text"]
            some_scalar = extract_scalar(current_text_value, config)
            accumulate_a_tuple.append(some_scalar)

        elif (
            token["type"] == "paragraph"
            and token.get("children")
            and all(_.get("type") in ("text", "codespan", "strong", "emphasis", "linebreak") for _ in token["children"])
        ):
            # E.g. "Cat *and* Dog", which is 3 child tokens because of formatting
            # Also handles hard linebreaks (two trailing spaces → linebreak token)
            current_value: str = inline_text(token, config)
            scalar = extract_scalar(current_value, config)
            accumulate_a_tuple.append(scalar)
        elif (
            token["type"] == "paragraph"
            and token.get("children")
            and len(token["children"]) == 1
            and token["children"][0]["type"] == "text"
        ):
            # Handle images
            if token["children"][0]["type"] == "image":
                scalar = extract_bytes(token["children"][0]["src"], config)
            else:
                raise NotImplementedError()
            accumulate_a_tuple.append(scalar)
        elif token["type"] == "block_code":
            # See markmodule for treating block_code as code. Can't easily do it here.
            # Treat block code as just more text, no "styling"
            continuation_value: str = token["text"]
            scalar = extract_scalar(continuation_value, config)
            # continuation of text
            if return_value:
                # mypy isn't sure if scalar is always a string.
                accumulate_a_tuple.append(str(return_value) + "\n\n" + str(scalar))
            else:
                accumulate_a_tuple.append(scalar)
        elif token["type"] == "heading":
            # handled elsewhere?
            raise TypeError("Unconsumed header... shouldn't be in AST by this point.")
        elif token["type"] == "def_list":
            # A def_list may hold several header/item pairs. mistune 2 usually emitted one
            # def_list per pair, but mistune 3 groups every pair of a run into a single
            # node, so walk the children in order and emit each pair as it completes.
            list_header = None
            list_item = None
            for item in token["children"]:
                if item["type"] == "def_list_header":
                    if list_header is not None and list_item is not None:
                        accumulate_a_tuple.append({list_header: list_item})
                    list_header = cast(str, item["text"])
                    list_item = None
                elif item["type"] == "def_list_item":
                    list_item = cast(str, item["text"])
                else:
                    raise TypeError("Expected only list header/list item in definition list")
            # TODO: Support full dictionary
            if list_header and list_item:
                accumulate_a_tuple.append({list_header: list_item})
            else:
                raise TypeError("Malformed definition-as-dictionary")
        else:
            pass
            # This is probably mixed content.
            # e.g. a paragraph + list + something + something
            # raise NotImplementedError(
            #     f"Probably mixed content (tuple) where a single scalar/list/dict was expected. {token['type']}"
            # )
    if len(accumulate_a_tuple) == 0:
        # Found nothing.
        return None
    if len(accumulate_a_tuple) == 1:
        # Found only 1 thing.
        return accumulate_a_tuple[0]

    # This probably means that the markdown is more of a DOM than a data structure.
    # Found a mixture of things. I guess those are tuples.
    return cast(SerializableTypes, tuple(accumulate_a_tuple))


def missing_top_key(result: MistuneTokenList):
    """The ATX-header root dictionary will discard the top part of the document without an starting key,
    e.g. a h1/# token"""
    found: list[dict[str, Any]] = []
    for token in result:
        if token["type"] == "newline":
            continue
        if token["type"] == "paragraph" and token.get("children"):
            possible_whitespace = strip_formatting(token)
            if possible_whitespace.strip() == "":
                continue
        if token["type"] == "heading" and not found:
            return False
        found.append(token)
    return True


def load(value: TextIO, config: Config | None = None, object_hook=None) -> SerializableTypes:
    """
    Convert certain markdown streams into simple Python types

    >>> import io
    >>> load(io.StringIO("- a\\n- b\\n - c\\n"))
    ['a', 'b', 'c']
    """
    if not config:
        config = Config()

    # too much is RawText?
    # d = Document([marks.read()])
    # output = ast_renderer.get_ast(d)
    # assert output

    # Better!
    # markdown = marko.Markdown(renderer=ASTRenderer)
    # rerendered = markdown(marks.read())
    # assert rerendered

    string_value = value.read()
    # TODO: maybe only do this if top level is block_code
    string_value = textwrap.dedent(string_value)

    # Empty document
    if not string_value:
        # Exists to improve round-tripping for unit tests
        return cast(SerializableTypes, config.empty_string_is)

    # Enable def_list by default for another dictionary format.
    result = parse_markdown(string_value)

    # Process a list
    if len(result) == 1 and result[0]["type"] == "list":
        return process_list(result[0], config)

    dict_wrapper = False
    # handle ATX-dict-like headers
    has_headers = any(item["type"] == "heading" for item in result)

    if has_headers:
        # handle people skipping to ## or ###
        minimum = min(item["level"] if item["type"] == "heading" else 100000000 for item in result)
        if missing_top_key(result) and config.deserialized_add_missing_key:
            result = parse_markdown("#" * minimum + f" {config.deserialized_missing_key_name}\n\n" + string_value)
        outermost_dict = process_headers(result, config)
    else:
        dict_wrapper = True
        outermost_dict = {None: process_list_of_tokens(result, config)}

    # if possible_dict and possible_dict.get("python_type"):
    #     python_type = possible_dict.get("python_type")
    #     if constructor := globals().get(python_type):
    #         if hasattr(constructor, "__getstate__"):
    #             possible_dict = constructor.__setstate__(possible_dict)
    #         else:
    #             constructor(**possible_dict)

    # really? do I misunderstand this?
    if object_hook:
        return object_hook(outermost_dict)

    if dict_wrapper:
        # Not ATX
        # mypy can't tell what is going on with dict_wrapper
        return cast(SerializableTypes, outermost_dict.get(None))
    # mypy can't tell what is going on with dict_wrapper
    return cast(SerializableTypes, outermost_dict)


def walk_dict(outermost_dict: PossibleDictTypes, config: Config) -> PossibleDictTypes:
    """Process all lists of tokens found anywhere in this dictionary"""
    if isinstance(outermost_dict, dict):
        for current_key, list_or_dict_of_tokens in outermost_dict.items():
            if list_or_dict_of_tokens is None:
                continue
            if isinstance(list_or_dict_of_tokens, list):
                outermost_dict[current_key] = process_list_of_tokens(
                    cast(MistuneTokenList, list_or_dict_of_tokens), config
                )
            elif isinstance(list_or_dict_of_tokens, dict):
                outermost_dict[current_key] = cast(
                    SerializableTypes, walk_dict(cast(PossibleDictTypes, list_or_dict_of_tokens), config)
                )
            else:
                raise NotImplementedError("Expected list or dict")
    return outermost_dict


def handle_series_of_children(config: Config, most_recent_key: str, possible_dict: DictTypes, series_of_children):
    """Handle a series of children, which may be text, images, or links."""
    for inner_token in series_of_children:
        if inner_token["type"] == "image":
            possible_dict[most_recent_key] += extract_bytes(inner_token["src"], config)
        elif inner_token["type"] in ("image", "link"):
            logging.warning("not handling image or link")
            continue
        if "text" not in inner_token:
            raise NotImplementedError("Not text like?")
        continuation_value: str = inner_token["text"]
        scalar = extract_scalar(continuation_value, config)
        # continuation of text
        # HACK: str() to make mypy happy.
        possible_dict[most_recent_key] = str(possible_dict[most_recent_key]) + "\n\n" + str(scalar)

    return most_recent_key
