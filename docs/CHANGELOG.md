# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- Python 3.15 support.
- Lists of nested dictionaries round trip: a dictionary that doesn't fit in a table becomes a list item with headers in it (`- # name`), and such items load as dictionaries. Config: `serialize_list_of_dicts_as_table`
- Tuples serialize as ordered lists, at any depth. They load as tuples with `ordered_list_as_tuple=True`.
- `complex`, `decimal.Decimal` and `uuid.UUID` serialize, and load as such with `infer_complex_types`, `infer_decimal_types` and `infer_uuid_types`.
- Text in the format of `serialized_datetime_format` loads as a `datetime.datetime`, and text in the format of `serialize_date_format` as a `datetime.date`.
- `preserve_formatting_as_unicode` works, when loading and when dumping.
- Bytes in lists load as bytes.

### Changed

- Breaking: a dictionary in a dictionary serializes as nested headers, so that it loads as a dictionary. For the one-row tables of 2.x use `serialize_child_dict_as_table=True`.
- Breaking: a list in a dictionary serializes below a header instead of as a nested list, so that it keeps its key.
- Breaking: `serialize_child_dict_as_table` is no longer about lists of dictionaries, use `serialize_list_of_dicts_as_table`.
- Breaking: dictionaries more than 6 levels deep raise `ValueError`, instead of writing headers that markdown doesn't have.
- On Python 3.14 and older, Markdown is now parsed with mistune 3 as on 3.15: code and HTML blocks no longer keep trailing blank lines, and a few edge cases (nested emphasis, reference links, lazy blockquotes) parse differently.
- Requires Python 3.11 or newer; Python 3.9-3.10 are no longer supported.

### Removed

- The Rust extension, which was never more than a placeholder.
- `Config.parse_yaml_frontmatter`, which never did anything.

### Fixed

- Tables whose rows have their keys in different orders no longer swap values, and rows with different keys get blank cells instead of a broken table (#26).
- `convert_markdown_to_json()` no longer fails on dates (#24).
- A `|` in a table cell is escaped, instead of breaking the table.
- Tables with formatted text in a cell, without outer pipes, or with rows of dashes or blanks load correctly, and text with two pipes is no longer taken for a table.
- Text next to a table or an image is no longer dropped.
- Lists of lists keep their nesting.
- `dump_all()` puts the separator after a scalar on a line of its own.
- `Config(tables_become_list_of_lists=True)` is accepted.
- `serialize_tables_tabulate_style` works, it always fell back to the built-in tables or wrote one character per row.
- fixed: hard line breaks in paragraphs no longer trigger a mixed-content validation warning.

### Security

- Require mistune 3.3 or newer on every Python version; mistune 2.x has unfixed security advisories.

## [2.0.0] - 2026-03-26

### Added

- Correction: several features listed below were taken out before the release. 2.0.0 has no support for tuples, YAML front matter, complex numbers, Decimal and UUID, `preserve_formatting_as_unicode` has no effect, there is no `is_flat_dict()`, ordered lists load as lists by default, and non-flat child dicts still become tables. All but front matter are in the next release.
- Tuples serialize as markdown ordered lists and ordered lists deserialize as tuples. Config: `serialize_tuples_as_ordered_lists`, `ordered_list_as_tuple`
- Unicode text formatting module converts markdown bold/italic/code to Unicode Mathematical Alphanumeric Symbols for round-trip preservation. Functions: `to_bold()`, `to_italic()`, `to_monospace()`, `from_bold()`, `from_italic()`, `from_monospace()`, `markdown_inline_to_unicode()`, `unicode_to_markdown()`. Config: `preserve_formatting_as_unicode`
- YAML front matter support via new `loads_with_frontmatter()` and `dumps_with_frontmatter()` functions. Config: `parse_yaml_frontmatter`
- Complex number serialization and deserialization for the Python `complex` type (e.g., `3+4j`). Config: `infer_complex_types`
- Decimal serialization and deserialization using `decimal.Decimal` instead of float. Config: `infer_decimal_types`
- UUID serialization and deserialization with pattern detection. Config: `infer_uuid_types`
- `is_flat_dict()` helper for table heuristic decisions

### Changed

- `infer_scalar_types=False` now returns strings for everything, bypassing bool/None/date inference (previously those checks ignored this flag)
- `none_values` config list is now consulted during deserialization (previously only `none_string` was checked)
- Ordered lists now deserialize as tuples by default. Config: `ordered_list_as_tuple=True`
- Non-flat child dicts containing nested dicts or lists now serialize as ATX headers instead of tables, even when `serialize_child_dict_as_table=True`
- `serialize_child_dict_as_table=False` now recurses with deeper ATX headers (`## key`) instead of bullet-style `- key : value`

### Fixed

- `dump_all()` stream version now correctly emits `---` separators between documents (counter variable was never incremented)
- `datetime.datetime` now serializes with time component using `serialized_datetime_format` (previously `isinstance(value, datetime.date)` matched before the `datetime.datetime` check)
- Negative integers like `-5` now correctly deserialize as `int` (previously `isnumeric()` returned False for negative numbers, causing fallthrough to `float()`)
- Documents with 3+ levels of ATX headers now deserialize correctly as nested dicts instead of raising `TypeError("Unconsumed header...")`
- Child dicts containing nested dicts or lists now use ATX header recursion instead of being forced into flat table serialization

## [1.6.4] - 2026-03-08

### Added

- Support for more complex table headers
- Support for documents with just headers

### Fixed

- Fixed broken wheel
- Fixed package vulnerabilities

## [1.6.3] - 2026-03-02

### Removed

- This version was yanked from PyPI

### Added

- Support for more complex table headers

### Changed

- Updated pre-commit hooks

### Fixed

- Fixed various package vulnerabilities

## [1.6.2] - 2023-06-17

### Added

- Python 3.14 support

### Changed

- Switched to uv for package management
- Improved GitHub Actions workflows
- Improved build system

## [1.6.1] - 2023-06-09

### Added

- Python 3.9 support

## [1.6.0] - 2023-06-09

### Changed

- Add stress-test examples covering diverse markdown structures to exercise the deserializer
- Add `serialize_child_dict_as_table` config flag to control child dict serialization path

## [1.5.1] - 2023-06-08

### Changed

- Better table support
- Less ambitious image type handling

### Fixed

- Fix mypy typing
- Pin mistune to \<3.0.0

## [1.5.0] - 2023-06-01

### Changed

- Improve internal build and CI configuration
- Tables less buggy

## [1.4.0] - 2023-05-31

### Added

- Better table support
- ATX headers as dictionary support

## [1.3.0] - 2023-05-26

### Added

- Add GitHub Actions CI workflow
- Add example scripts with round-trip verification reporting
- Add CLI and devcontainer configuration

## [1.2.0] - 2023-05-13

### Added

- Support for binary data serialized as images with data URLs
- Code blocks importable as modules

## [1.1.0] - 2023-03-19

### Added

- Add `dumps_all` / `loads_all` functions mirroring the json module interface
- Add `split_file` utility for extracting code blocks from markdown
- Add `list_bullet_style` config option to control bullet style in serialized output
- Add docstrings to all `Config` fields

## [1.0.0] - 2023-03-19

### Added

- Basic markdown to Python data serialization
- Python to markdown deserialization
- CLI support
- Functions similar to json dumps/loads

## [0.2.0] - 2023-03-18

### Added

- Initial release

[0.2.0]: https://github.com/matthewdeanmartin/markpickle/releases/tag/v0.2.0
[1.0.0]: https://github.com/matthewdeanmartin/markpickle/compare/v0.2.0...v1.0.0
[1.1.0]: https://github.com/matthewdeanmartin/markpickle/compare/v1.0.0...v1.1.0
[1.2.0]: https://github.com/matthewdeanmartin/markpickle/compare/v1.1.0...v1.2.0
[1.3.0]: https://github.com/matthewdeanmartin/markpickle/compare/v1.2.0...v1.3.0
[1.4.0]: https://github.com/matthewdeanmartin/markpickle/compare/v1.3.0...v1.4.0
[1.5.0]: https://github.com/matthewdeanmartin/markpickle/compare/v1.4.0...v1.5.0
[1.5.1]: https://github.com/matthewdeanmartin/markpickle/compare/v1.5.0...v1.5.1
[1.6.0]: https://github.com/matthewdeanmartin/markpickle/compare/v1.5.1...v1.6.0
[1.6.1]: https://github.com/matthewdeanmartin/markpickle/compare/v1.6.0...v1.6.1
[1.6.2]: https://github.com/matthewdeanmartin/markpickle/compare/v1.6.1...v1.6.2
[1.6.3]: https://github.com/matthewdeanmartin/markpickle/compare/v1.6.2...v1.6.3
[1.6.4]: https://github.com/matthewdeanmartin/markpickle/compare/v1.6.3...v1.6.4
[2.0.0]: https://github.com/matthewdeanmartin/markpickle/compare/v1.6.4...v2.0.0
[unreleased]: https://github.com/matthewdeanmartin/markpickle/compare/v2.0.0...HEAD
