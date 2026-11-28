import pytest

import click
from click.shell_completion import ShellComplete
from click.testing import CliRunner


def build(**group_kw):
    @click.group(**group_kw)
    def cli():
        pass

    @cli.command(aliases=["co", "ck"])
    @click.option("--n", type=int)
    @click.pass_context
    def checkout(ctx, n):
        """Switch branches."""
        click.echo(f"{ctx.info_name}|{ctx.command_path}|{ctx.parent.invoked_subcommand}|{n}")

    @cli.command()
    def status():
        click.echo("status")

    return cli


def run(cli, args, **kw):
    return CliRunner().invoke(cli, args, prog_name="cli", **kw)


@pytest.mark.parametrize("token", ["co", "ck"])
def test_dispatch_uses_registered_name(token):
    r = run(build(), [token, "--n", "3"])
    assert r.output == "checkout|cli checkout|checkout|3\n"


def test_registered_name_differs_from_command_name():
    cli = click.Group("cli")
    cmd = click.Command("inner", aliases=["i"], callback=lambda: click.echo(click.get_current_context().info_name))
    cli.add_command(cmd, "outer")
    assert run(cli, ["i"]).output == "outer\n"


def test_usage_error_and_help_use_registered_name():
    r = run(build(), ["co", "--n", "x"])
    assert r.exit_code == 2 and "Usage: cli checkout [OPTIONS]" in r.output
    assert "Usage: cli checkout [OPTIONS]" in run(build(), ["co", "--help"]).output


def test_attribute_and_type_check():
    assert click.Command("a", aliases=["b"]).aliases == ("b",)
    assert click.Command("a").aliases == ()
    assert click.Group("a", aliases=["g"]).aliases == ("g",)
    with pytest.raises(TypeError):
        click.Command("a", aliases="bc")


def test_help_listing():
    out = run(build(), ["--help"]).output
    assert "\n  checkout (co, ck)  Switch branches.\n" in out
    assert "\n  status" in out and "status (" not in out


def test_help_width_accounts_for_label():
    cli = click.Group("cli")
    cli.add_command(click.Command("deploy", aliases=["dp", "ship"], help="word " * 40))
    out = CliRunner().invoke(cli, ["--help"], terminal_width=60).output
    lines = out.split("Commands:\n")[1].splitlines()
    assert len(lines) == 1
    assert lines[0].startswith("  deploy (dp, ship)  word")
    assert lines[0].endswith("...")


def test_real_name_wins_over_alias_in_lazy_group():
    class Lazy(click.Group):
        table = {
            "a": click.Command("a", aliases=["b"], callback=lambda: click.echo("A")),
            "b": click.Command("b", callback=lambda: click.echo("B")),
            "c": click.Command("c", aliases=["see"], callback=lambda: click.echo("C")),
        }

        def list_commands(self, ctx):
            return ["a", "b", "c", "ghost"]

        def get_command(self, ctx, name):
            return self.table.get(name)

    cli = Lazy()
    assert run(cli, ["b"]).output == "B\n"
    assert run(cli, ["see"]).output == "C\n"


def test_token_normalize_raw_then_normalised():
    cli = click.Group("cli", context_settings={"token_normalize_func": str.lower})
    cli.add_command(click.Command("one", aliases=["X"], callback=lambda: click.echo("one")))
    cli.add_command(click.Command("two", aliases=["x", "zz"], callback=lambda: click.echo("two")))
    assert run(cli, ["X"]).output == "one\n"
    assert run(cli, ["x"]).output == "two\n"
    assert run(cli, ["ZZ"]).output == "two\n"


def test_chain_and_hidden():
    cli = click.Group("cli", chain=True)
    cli.add_command(click.Command("build", aliases=["b"], callback=lambda: click.echo("build")))
    cli.add_command(click.Command("secret", aliases=["s"], hidden=True, callback=lambda: click.echo("secret")))
    assert run(cli, ["b", "s", "b"]).output == "build\nsecret\nbuild\n"
    out = run(cli, ["--help"]).output
    assert "secret" not in out and "build (b)" in out


def test_unknown_command_still_errors():
    r = run(build(), ["zzz"])
    assert r.exit_code == 2 and "No such command 'zzz'" in r.output
    assert run(build(), ["ck", "--n=1"]).exit_code == 0


def completions(cli, incomplete):
    comp = ShellComplete(cli, {}, "cli", "_CLI_COMPLETE")
    return [c.value for c in comp.get_completions([], incomplete)]


def test_completion_rules():
    cli = build()
    cli.add_command(click.Command("secret", aliases=["cs"], hidden=True))
    assert completions(cli, "") == ["checkout", "status"]
    assert completions(cli, "c") == ["checkout"]
    assert completions(cli, "ck") == ["ck"]
    assert completions(cli, "co") == ["co"]
    assert completions(cli, "cs") == []
    assert completions(cli, "q") == []


def test_completion_offers_only_first_matching_alias():
    cli = click.Group("cli")
    cli.add_command(click.Command("remove", aliases=["del", "delete"], help="Remove."))
    assert completions(cli, "de") == ["del"]
    assert completions(cli, "dele") == ["delete"]


@pytest.mark.parametrize(
    ("name", "aliases"),
    [("other", ["co"]), ("other", ["status"]), ("co", []), ("other", ["other"])],
)
def test_collisions_rejected_and_not_added(name, aliases):
    cli = build()
    before = dict(cli.commands)
    with pytest.raises(ValueError):
        cli.add_command(click.Command(name, aliases=aliases))
    assert cli.commands == before


def test_collision_via_decorator_and_constructor():
    cli = build()
    with pytest.raises(ValueError):
        cli.command("other", aliases=["ck"])(lambda: None)
    a = click.Command("a", aliases=["z"])
    b = click.Command("b", aliases=["z"])
    with pytest.raises(ValueError):
        click.Group("g", commands=[a, b])
    with pytest.raises(ValueError):
        click.Group("g", commands={"a": a, "z": click.Command("z")})


def test_replacing_an_entry_frees_its_aliases():
    cli = build()
    cli.add_command(click.Command("checkout", aliases=["co"], callback=lambda: click.echo("new")))
    assert run(cli, ["co"]).output == "new\n"
    cli.add_command(click.Command("other", aliases=["ck"]))
    assert cli.commands["other"].aliases == ("ck",)
