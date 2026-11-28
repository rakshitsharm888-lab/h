# Subcommand aliases

Add built-in support for short alternative names for subcommands (`git co` for `checkout`).

## API

`click.Command` (and therefore `click.Group`, `@click.command`, `@group.command`, `@group.group`) accepts `aliases`, a sequence of strings, default empty. It is stored as the `aliases` attribute, always a tuple. Passing a single string instead of a sequence raises `TypeError`.

## Dispatch

- A group resolves a token to a subcommand by first trying real command names (existing behaviour, including `token_normalize_func`). Only if that finds nothing does it look for a subcommand listing the token in its `aliases`. A real command name therefore always wins over an alias.
- With a `token_normalize_func`, the raw token is tried as an alias first, then the normalised token.
- Alias lookup works through `list_commands` and `get_command`, so it also works for `Group` subclasses that load commands lazily.
- When a command is invoked through an alias, it behaves exactly as if its **registered name** (the name under which the group knows it, which may differ from `Command.name`) had been typed: `ctx.info_name`, `ctx.command_path`, usage/help/error text and the parent's `ctx.invoked_subcommand` all use the registered name.
- Works in chained groups too.
- Hidden commands can still be invoked through their aliases.
- Unknown tokens produce the same "no such command" error as before.

## Help

In the `Commands:` listing, a visible command with aliases is shown as the registered name followed by its aliases in declaration order, in parentheses, separated by comma and space: `checkout (co, ck)`. The existing width calculation for short help must take this longer label into account. Commands without aliases look as before.

## Shell completion

Completing a subcommand name keeps offering registered names as before. In addition, when the incomplete text is not empty, a visible command whose registered name does **not** start with it, but which has an alias that does, contributes one completion: the first such alias. Aliases are never offered for empty input, and never alongside the registered name of the same command. Hidden commands offer nothing.

## Collisions

Registering must raise `ValueError` if it would make a name ambiguous between two different entries of the same group:

- a new command's alias equals another entry's name or alias;
- a new command's name equals another entry's alias.

This applies to `add_command`, the `command`/`group` decorators of a group, and the `commands` argument of the `Group` constructor (mapping or sequence). A rejected command must not be added. Registering again under an already used **name** keeps replacing that entry, as before, and the replaced entry's aliases no longer count. A command may not list its own registered name as an alias (`ValueError`).
