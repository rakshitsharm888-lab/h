# Add parameter relationship rules to Click options

CLI authors often hand-write checks such as "`--json` cannot be used with `--quiet`" or "`--password` needs `--user`". Add declarative support for this.

## API

`click.option` / `click.Option` accept two new keyword arguments, also stored as attributes of the same names on the `Option`:

- `requires`: names of sibling parameters that must be supplied whenever this option is supplied.
- `conflicts_with`: names of sibling parameters that may not be supplied together with this option.

Each accepts a single string or a sequence of strings; the attribute is always a tuple (empty by default). A name is the **Python parameter name** (`output_file`, not `--output-file`) and may refer to an option or an argument of the same command.

## When is a parameter "supplied"?

A parameter counts as supplied when its value source is anything other than `ParameterSource.DEFAULT`: command line, environment variable (including `auto_envvar_prefix`), `default_map`, or prompt. A value coming from the parameter's own default never counts, even if that default is truthy. The value itself is irrelevant: passing `--no-color` or an explicit value equal to the default still counts as supplied.

## Rules

1. Check after all parameters of the command have been processed, and before the command callback runs. The rules apply to commands and to groups.
2. `conflicts_with` is symmetric: declaring it on one side is enough.
3. All conflicts are checked before any requirement. Only the first violation is reported.
4. Conflicts are examined following the order in which parameters are declared on the command (the first offending pair in that order, earlier parameter named first). Requirements are examined in declaration order too, and for one option in the order of its `requires` tuple.
5. A violation is a `click.UsageError` (exit code 2) with exactly one of these messages:
   - `'--a' cannot be used with '--b'.`
   - `'--a' requires '--b'.`

   For an option, the quoted label is its longest spelling among its primary option strings (for `"-j", "--json"` it is `--json`). For an argument, it is the argument's human readable name (for example `SOURCE`).
6. `requires` applies only when the declaring option is supplied. It is one-directional.
7. No checks happen during resilient parsing (shell completion).
8. Programming errors raise `TypeError`: an option naming itself in either argument (raised when the option is created), or naming a parameter that does not exist on the command (raised when the command parses arguments, even if the option was not supplied).

Existing behaviour of commands that do not use these arguments must not change.
