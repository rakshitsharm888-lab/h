import pytest

import click
from click.testing import CliRunner


def help_of(cmd):
    r = CliRunner().invoke(cmd, ["--help"], terminal_width=80)
    assert r.exit_code == 0, r.output
    return r.output


def command(*params, **kw):
    return click.Command("cli", params=list(params), **kw)


def opt(name, **kw):
    kw.setdefault("help", name.strip("-") + " help")
    return click.Option([name], **kw)


def test_attribute_and_default():
    assert click.Option(["--a"], help_panel="Net").help_panel == "Net"
    assert click.Option(["--a"]).help_panel is None


@pytest.mark.parametrize("bad", ["", "   ", 3, ["Net"]])
def test_invalid_panel(bad):
    assert click.Option(["--a"], help_panel="ok").help_panel == "ok"
    with pytest.raises(TypeError, match="help_panel"):
        click.Option(["--a"], help_panel=bad)


def test_exact_layout_order_and_alignment():
    cmd = command(
        opt("--host", help_panel="Network"),
        opt("--verbose-logging-output", is_flag=True),
        opt("--user", help_panel="Auth"),
        opt("--port", help_panel="Network"),
    )
    assert help_of(cmd) == (
        "Usage: cli [OPTIONS]\n"
        "\n"
        "Options:\n"
        "  --verbose-logging-output  verbose-logging-output help\n"
        "  --help                    Show this message and exit.\n"
        "\n"
        "Network:\n"
        "  --host TEXT               host help\n"
        "  --port TEXT               port help\n"
        "\n"
        "Auth:\n"
        "  --user TEXT               user help\n"
    )


def test_alignment_driven_by_option_inside_a_panel():
    cmd = command(opt("--a", help_panel="P"), opt("--a-much-longer-name", help_panel="Q"))
    lines = help_of(cmd).splitlines()
    cols = {line.index(word) for line, word in
            [(l, "Show") for l in lines if "Show" in l]
            + [(l, "a help") for l in lines if l.endswith("  a help")]
            + [(l, "a-much-longer-name help") for l in lines if l.endswith("help") and "longer" in l]}
    assert len(cols) == 1


def test_very_long_spelling_wraps_and_columns_stay_aligned():
    long = "--" + "x" * 40
    cmd = command(opt(long, help="long help"), opt("--b", help_panel="P", help="bee"))
    lines = help_of(cmd).splitlines()
    bee = next(l for l in lines if l.endswith("bee"))
    assert bee.startswith("  --b TEXT")
    assert bee.index("bee") == 34
    i = next(n for n, l in enumerate(lines) if "x" * 40 in l)
    assert lines[i + 1] == " " * 34 + "long help"
    shown = next(l for l in lines if "Show this" in l)
    assert shown.index("Show") == 34
    assert "P:" in lines


def test_hidden_options_do_not_create_or_order_panels():
    cmd = command(
        opt("--s", help_panel="Secret", hidden=True),
        opt("--h", help_panel="Beta", hidden=True),
        opt("--a", help_panel="Alpha"),
        opt("--b", help_panel="Beta"),
    )
    out = help_of(cmd)
    assert "Secret" not in out
    assert out.index("Alpha:") < out.index("Beta:")


def test_no_options_heading_without_ungrouped():
    cmd = command(opt("--a", help_panel="Alpha"), add_help_option=False)
    r = click.Context(cmd, info_name="cli")
    out = cmd.get_help(r)
    assert "Options:" not in out
    assert "Alpha:\n  --a TEXT  a help" in out


def test_options_title_merges_in_declaration_order():
    cmd = command(opt("--a"), opt("--b", help_panel="Options"), opt("--c"), opt("--d", help_panel="D"))
    out = help_of(cmd)
    assert out.count("Options:") == 1
    assert out.index("--a ") < out.index("--b ") < out.index("--c ") < out.index("--help") < out.index("D:")


def test_titles_case_sensitive():
    out = help_of(command(opt("--a", help_panel="net"), opt("--b", help_panel="Net")))
    assert "\nnet:\n" in out and "\nNet:\n" in out


def test_group_commands_section_follows_panels():
    group = click.Group("cli", params=[opt("--a", help_panel="Alpha")])
    group.add_command(click.Command("run", help="Run it."))
    out = help_of(group)
    assert out.index("Options:") < out.index("Alpha:") < out.index("Commands:")
    assert "\n  run  Run it.\n" in out
