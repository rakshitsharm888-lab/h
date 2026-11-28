# Inherit an option's default from another parameter

CLIs often want "`--read-host` defaults to whatever `--host` is". Doing this with callbacks depends on the order the user types options. Add declarative support.

## API

`click.option` / `click.Option` accept `default_from`: the Python name of another parameter (option or argument) of the same command, or `None` (default). It is stored as the `default_from` attribute.

## Value precedence

For an option with `default_from`:

1. command line
2. environment variable
3. `default_map`
4. the final value of the referenced parameter, **if it is not `None`**
5. the option's own `default`

Step 4 uses the referenced parameter's final value wherever that value came from, including its own default, and after its type conversion and callback. Falsy values other than `None` (such as `0`, `False` or an empty string) are inherited. When a value is inherited, the option's own `default` is not evaluated (a callable default is not called).

An inherited value is processed like any other value of this option: it goes through this option's type conversion and callback. It satisfies `required=True`. If neither step 4 nor step 5 yields a value, the usual rules for a missing value apply. `ctx.get_parameter_source` reports `ParameterSource.DEFAULT` for an inherited value.

## Ordering

- The result must not depend on the order of options on the command line, nor on the order of declaration: the referenced parameter is always processed before the parameter that inherits from it.
- Chains work (`c` from `b`, `b` from `a`).
- Apart from moving referenced parameters earlier when necessary, Click's existing parameter processing order (including eager parameters such as `--help`) is preserved.

## Programming errors (`TypeError`)

For every error in this section, the error message contains `default_from`.

- Raised when the option is created: `default_from` naming the option itself, or combining `default_from` with `prompt`.
- Raised when the command parses its arguments: a name that is not a parameter of the command, a referenced parameter with `expose_value=False`, or a cycle of references.

Commands that do not use `default_from` must behave exactly as before.
