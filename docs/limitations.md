# Things That Will Not Work

markpickle is a **lossy** serializer. Markdown lacks many concepts that Python has, so not everything round-trips cleanly. This page documents what won't work and why.

## Empty and Falsy Values

Empty collections and None all serialize to the same empty string:

```python
markpickle.dumps(None)   # ""
markpickle.dumps({})     # ""
markpickle.dumps([])     # ""
```

There is no way to distinguish these after serialization. They all deserialize back to `""`.

## Scalar Type Ambiguity

Once serialized, a number and its string representation are identical:

```python
markpickle.dumps(42)    # "42"
markpickle.dumps("42")  # "42"
```

When deserializing, `"42"` becomes `int(42)` if `infer_scalar_types=True`. The original type is lost. The same applies to floats, booleans, dates, and None.

With `infer_scalar_types=False` nothing is inferred, everything stays a string.

## Strings With Markdown Syntax

Strings containing markdown control characters will be interpreted as structure:

```python
markpickle.dumps("# Not a header")  # "# Not a header"
markpickle.loads("# Not a header")  # {"Not a header": None}  -- oops!
```

Problematic characters: `#`, `-`, `*`, `|`, `>`, `[`, `]`, `` ` ``, `_`, `~`, `\n`

There is no escaping mechanism, except for `|` in tables. If your string data contains markdown syntax, it will not round-trip correctly.

## Table Rows With Different Keys

A table has the same columns in every row, so a missing key comes back as a blank:

```python
original = [{"a": 1}, {"a": 2, "b": 3}]
markpickle.loads(markpickle.dumps(original))  # [{"a": 1, "b": ""}, {"a": 2, "b": 3}]
```

Use `Config(serialize_list_of_dicts_as_table=False)` if that matters.

## Child Dictionaries as Tables

With `serialize_child_dict_as_table=True` a flat child dictionary becomes a table, and tables load as a **list** of dictionaries:

```python
config = Config(serialize_child_dict_as_table=True)
original = {"k": {"a": 1, "b": 2}}
markpickle.loads(markpickle.dumps(original, config=config))  # {"k": [{"a": 1, "b": 2}]}
```

## Sets and Frozensets

Not directly supported. Sets have no Markdown equivalent. Use the `default` callback:

```python
config = Config()
config.default = lambda x: str(sorted(x)) if isinstance(x, (set, frozenset)) else str(x)
```

## Deeply Nested Dictionaries

ATX headers go to level 6 (`######`), so dictionaries can only be directly inside each other 6 levels deep. `dumps` raises `ValueError` beyond that. A list in between starts over at level 1.

## Tuples Load as Lists

Tuples serialize as numbered lists. Numbered lists are common in hand-written Markdown, so they load as lists unless you use `Config(ordered_list_as_tuple=True)`.

## Keys Must Be Strings

Dict keys are rendered as ATX headers or table headers, both of which are text. Non-string keys are converted via `str()`:

```python
markpickle.dumps({1: "one"})  # "# 1\n\none\n"
markpickle.loads("# 1\n\none\n")  # {"1": "one"}  -- key is now a string
```

## Whitespace Sensitivity

Leading/trailing whitespace in strings is not preserved. Markdown collapses whitespace.

```python
markpickle.dumps("  hello  ")   # "  hello  "
markpickle.loads("  hello  ")   # "hello"  -- stripped
```

## Unicode Math Symbols Limitations

The Unicode text formatting feature (`preserve_formatting_as_unicode`) has limitations:

- Only covers ASCII letters (a-z, A-Z) and digits (0-9)
- Punctuation, spaces, and non-Latin characters are not converted
- Some fonts render mathematical symbols poorly
- Screen readers may not interpret them correctly
- String comparison breaks: `"hello" != to_bold("hello")`
- Search won't find Unicode-formatted text with plain text queries

## Arbitrary Markdown Won't Deserialize

markpickle is designed to round-trip **its own output**. Feeding it arbitrary README.md files or hand-written markdown will often produce unexpected results or raise errors. For parsing arbitrary markdown, use `mistune` or another markdown AST library directly.

## What DOES Round-Trip Cleanly

For reference, these types survive `dumps()` -> `loads()` intact:

- Non-empty strings (without markdown syntax characters)
- Integers
- Floats
- Booleans
- Dates and datetimes, to the second
- Bytes (via base64 data URLs)
- Non-empty lists and dicts of all of these, nested in any combination, if dicts have string keys
- With opt-in config: tuples, `Decimal`, `complex` and `UUID`
