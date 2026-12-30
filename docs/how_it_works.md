# How It Works

## Architecture

markpickle converts between Python objects and Markdown using a two-phase approach:

1. **Serialization** (`dumps`/`dump`): Walk the Python object tree and emit Markdown constructs
1. **Deserialization** (`loads`/`load`): Parse Markdown into an AST (via mistune), then walk the AST to reconstruct Python objects

## Markdown Constructs as Python Types

| Markdown Construct | Python Type | Direction |
| --- | --- | --- |
| Plain text | `str` | Both |
| Numeric text | `int`, `float` | Inferred on load |
| `True`/`False` | `bool` | Inferred on load |
| `None`/`nil` | `None` | Inferred on load |
| `YYYY-MM-DD` | `datetime.date` | Inferred on load |
| `YYYY-MM-DD HH:MM:SS` | `datetime.datetime` | Inferred on load |
| `- item` (unordered list) | `list` | Both |
| `1. item` (ordered list) | `tuple` | Dump, and load if opted in |
| `- # Header` | `dict` in a `list` | Both |
| `# Header` | dict key (level 1) | Both |
| `## Header` | nested dict key (level 2) | Both |
| `### Header` ... `###### Header` | deeper nesting (levels 3-6) | Both |
| `\| table \|` | `list[dict]` or `list[list]` | Both |
| `![alt](data:...)` | `bytes` | Both |
| `---` | document separator | Both |
| `**bold**`, `*italic*`, `` `code` `` | stripped (or Unicode symbols) | Load |
| `term\n: definition` | `dict` (single pair) | Load |

## Documents

Multiple Python objects can be stored in a single file, separated by horizontal rules (`---`). The `dumps_all`/`loads_all` functions handle this.

## Scalars

Scalars are the leaf values. During serialization, Python types are converted to their string representation. During deserialization, type inference attempts to recover the original type.

Type inference order: None -> bool -> int -> float -> date -> datetime -> string (fallback). UUID, complex and `Decimal` are recognized if opted in.

When `infer_scalar_types=False`, no inference runs and everything stays as a string.

## Dictionaries

Dictionaries use ATX headers (`#`, `##`, `###`, etc.) as keys. Each header starts a new key, and everything until the next same-level header is the value.

```
# key1          ->  {"key1": "value1", "key2": "value2"}

value1

# key2

value2
```

Nested dicts use deeper header levels:

```
# outer         ->  {"outer": {"inner": "value"}}

## inner

value
```

## Tables

A list of flat dictionaries (all scalar values) becomes a table with a column for every key. A dictionary with nested dicts or lists, bytes or line breaks in it doesn't fit in a table, so that list becomes bullets with headers inside.

A table always loads as a list. That is why a dictionary inside a dictionary uses headers, unless you ask for a table with `serialize_child_dict_as_table`.

Cells load as written, minus backslash escapes: `**bold**` in a cell keeps its asterisks.

## Lists

Unordered lists use bullet markers (`-`, `*`, or `+`). Nested lists are indented.

A list below a scalar is written as a sublist of its bullet, any other list gets a bullet of its own (`- - 1`).

Tuples are written as ordered lists (`1.`, `2.`, etc.). These load as tuples with `ordered_list_as_tuple=True`, and as lists otherwise.

## The AST

markpickle uses `mistune` in AST mode with the `def_list` plugin. The parser produces a token list that markpickle walks to build Python objects. The key token types handled:

- `heading` -> dict keys
- `list` -> Python lists (or tuples, if ordered and opted in)
- `paragraph` -> scalar values
- `block_code` -> string values
- `def_list` -> single-pair dicts
- Images with data URLs -> bytes

## Unicode Text Formatting

The `unicode_text` module provides a way to preserve inline formatting (`**bold**`, `*italic*`, `` `code` ``) through round-tripping by converting to Unicode Mathematical Alphanumeric Symbols. These are real Unicode characters that render in most contexts but don't require any markup.
