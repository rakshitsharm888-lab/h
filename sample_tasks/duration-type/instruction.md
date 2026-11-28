# Add a `click.Duration` parameter type

Timeouts and retention periods are common CLI inputs. Add a built-in type that converts compact duration strings into `datetime.timedelta`.

## API

- `click.Duration(min=None, max=None)`: a `click.ParamType` subclass. `min` and `max` are optional `datetime.timedelta` bounds, stored as attributes of the same names. Both bounds are inclusive. If both are given and `min` is greater than `max`, the constructor raises `ValueError`.
- `click.DURATION`: a ready-made instance without bounds.
- The type's `name` is `duration`, so the default metavar in help output is `DURATION`.

## Accepted input

- One or more `<integer><unit>` parts with no separators, where the units are `d` (days), `h` (hours), `m` (minutes) and `s` (seconds). Examples: `45s`, `1h30m`, `2d4h`, `90m`.
- Units must appear in strictly decreasing size (`d`, `h`, `m`, `s`) and each at most once. Parts may be skipped. Numbers have no upper limit per unit (`90m` is valid and equals `1h30m`).
- Units are case-insensitive. Leading and trailing whitespace is ignored.
- A bare non-negative integer such as `90` means seconds.
- `0` and `0s` are valid.
- A value that is already a `timedelta` is accepted unchanged (it is still bounds-checked), so `timedelta` defaults work.

Everything else is rejected, including: an empty string, signs, decimals, inner whitespace, unknown units, a unit without a number, a trailing number without a unit after another part (`1h30`), repeated or out-of-order units, and values too large to be represented by `timedelta`. Only ASCII digits count as digits.

## Errors

Failures are normal Click parameter errors (exit code 2):

- Unparseable input: `'<input>' is not a valid duration.` where `<input>` is the original string shown with Python `repr`.
- Out of range: `<value> is shorter than the minimum <bound>.` or `<value> is longer than the maximum <bound>.`

In range errors, both durations are written in canonical form: days, hours, minutes, seconds from largest to smallest, hours below 24, minutes and seconds below 60, zero parts omitted, and a zero duration written `0s`. For example `90m` is shown as `1h30m`, and 86400 seconds as `1d`.

## Introspection

`to_info_dict()` returns the usual type information plus the keys `min` and `max`, each either `None` or the bound's total seconds as an integer.

The type must work with `multiple=True`, tuple/`nargs` use, environment variables and string defaults, like other Click types.
