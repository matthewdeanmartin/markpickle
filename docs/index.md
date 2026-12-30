# markpickle

Lossy serialization of Python types to Markdown and back.

markpickle treats Markdown as a data serialization format. Markdown headers become dictionary keys, lists become Python lists, and tables represent lists of dictionaries. It creates predictable Markdown from Python objects and can parse structured Markdown back into Python types.

## Quick Example

```python
import markpickle

# Python dict -> Markdown
md = markpickle.dumps({"name": "Alice", "age": 30})
print(md)
# # name
#
# Alice
#
# # age
#
# 30

# Markdown -> Python dict
data = markpickle.loads("# name\n\nAlice\n\n# age\n\n30\n")
print(data)
# {'name': 'Alice', 'age': 30}
```

## What's New

See the [Change Log](CHANGELOG.md).

## Installation

```shell
pip install markpickle
```

## Documentation

- [Getting Started](getting_started.md) - Installation and basic usage
- [Examples](examples.md) - All supported type conversions with code
- [Configuration](configuration.md) - Every config option explained
- [Things That Will Not Work](limitations.md) - Known limitations and edge cases
- [Choosing a Library](choosing_a_library.md) - When to use markpickle vs alternatives
