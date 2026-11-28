# Titled option panels in help output

Commands with many options produce one long "Options" list. Let authors organise options into titled sections.

## API

`click.option` / `click.Option` accept `help_panel`, a title string or `None` (default). It is stored as the `help_panel` attribute. Passing anything other than `None` or a string with at least one non-whitespace character raises `TypeError` when the option is created; the error message contains `help_panel`.

## Rendering rules

1. Options without a panel stay in the `Options:` section, which is printed first. The automatically added help option belongs there.
2. Each panel is a further section whose heading is the panel title followed by a colon (for example `Network:`), rendered like the `Options:` section, with a blank line between sections.
3. Panels appear in the order in which each title is first seen among the command's visible options. Inside a section, options keep their declaration order. Options sharing a title join the same section even if they are not declared next to each other. Titles are compared exactly (case-sensitive).
4. Hidden options are never listed. A panel containing only hidden options is not printed and does not influence panel order. If there are no visible options without a panel (for example with `add_help_option=False`), the `Options:` heading is omitted.
5. A panel titled exactly `Options` is merged with the unpanelled options, keeping declaration order.
6. **Column alignment:** when at least one panel is shown, the description column starts at the same horizontal position in every option section. It is the position Click's normal two-column layout would use if all visible options were in one list (including its existing wrapping of very long option spellings onto their own line).
7. The `Arguments` section, the `Commands` section of groups and all other help text are unaffected. For commands that do not use `help_panel`, help output must be exactly as before.
