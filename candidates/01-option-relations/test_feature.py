import pytest

import click
from click.testing import CliRunner


def make(*options, **cmd):
    def callback(**kwargs):
        click.echo("ran")

    f = callback
    for opt in reversed(options):
        f = opt(f)
    return click.command(**cmd)(f)


def run(cmd, args, **kw):
    return CliRunner().invoke(cmd, args, **kw)


def test_conflict_message_and_exit_code():
    cmd = make(
        click.option("-j", "--json", "as_json", is_flag=True, conflicts_with="quiet"),
        click.option("--quiet", is_flag=True),
    )
    r = run(cmd, ["--quiet", "-j"])
    assert r.exit_code == 2
    assert "'--json' cannot be used with '--quiet'." in r.output
    assert "ran" not in r.output
    assert run(cmd, ["-j"]).output == "ran\n"
    assert run(cmd, ["--quiet"]).output == "ran\n"


def test_conflict_is_symmetric_and_declared_on_later_option():
    cmd = make(
        click.option("--a"),
        click.option("--b", conflicts_with=["a"]),
    )
    r = run(cmd, ["--b=1", "--a=2"])
    assert "'--a' cannot be used with '--b'." in r.output
    assert r.exit_code == 2


def test_requires_one_direction_and_tuple_order():
    cmd = make(
        click.option("--password", requires=("user", "host")),
        click.option("--host"),
        click.option("--user"),
    )
    r = run(cmd, ["--password=x"])
    assert r.exit_code == 2 and "'--password' requires '--user'." in r.output
    r = run(cmd, ["--password=x", "--user=u"])
    assert r.exit_code == 2 and "'--password' requires '--host'." in r.output
    assert run(cmd, ["--password=x", "--user=u", "--host=h"]).output == "ran\n"
    assert run(cmd, ["--user=u"]).output == "ran\n"


def test_defaults_are_not_supplied():
    cmd = make(
        click.option("--a", default="yes", conflicts_with="b", requires="c"),
        click.option("--b", default="yes"),
        click.option("--c", default="yes"),
    )
    assert run(cmd, []).output == "ran\n"
    assert run(cmd, ["--b=1"]).output == "ran\n"
    r = run(cmd, ["--a=yes"])
    assert "'--a' requires '--c'." in r.output


def test_negative_flag_counts_as_supplied():
    cmd = make(
        click.option("--color/--no-color", default=False, conflicts_with="plain"),
        click.option("--plain", is_flag=True),
    )
    r = run(cmd, ["--no-color", "--plain"])
    assert r.exit_code == 2 and "cannot be used with" in r.output


@pytest.mark.parametrize("how", ["envvar", "auto_envvar", "default_map", "prompt"])
def test_other_sources_count_as_supplied(how):
    extra = {
        "envvar": {"envvar": "THE_A"},
        "auto_envvar": {},
        "default_map": {},
        "prompt": {"prompt": True},
    }[how]
    cmd = make(
        click.option("--a", conflicts_with="b", **extra),
        click.option("--b"),
    )
    kw = {
        "envvar": {"env": {"THE_A": "1"}},
        "auto_envvar": {"auto_envvar_prefix": "APP", "env": {"APP_A": "1"}},
        "default_map": {"default_map": {"a": "1"}},
        "prompt": {"input": "1\n"},
    }[how]
    r = run(cmd, ["--b=2"], **kw)
    assert r.exit_code == 2, r.output
    assert "'--a' cannot be used with '--b'." in r.output


def test_conflicts_are_reported_before_requirements():
    cmd = make(
        click.option("--a", requires="z"),
        click.option("--z"),
        click.option("--b"),
        click.option("--c", conflicts_with="b"),
    )
    r = run(cmd, ["--a=1", "--b=1", "--c=1"])
    assert "'--b' cannot be used with '--c'." in r.output
    assert "requires" not in r.output


def test_first_conflicting_pair_in_declaration_order():
    cmd = make(
        click.option("--a", conflicts_with=("c", "b")),
        click.option("--b", conflicts_with="c"),
        click.option("--c"),
    )
    r = run(cmd, ["--c=1", "--b=1", "--a=1"])
    assert "'--a' cannot be used with '--b'." in r.output
    assert "'--c'" not in r.output


def test_argument_target_uses_readable_name():
    cmd = click.Command(
        "x",
        params=[click.Argument(["source"], required=False), click.Option(["--stdin"], is_flag=True, conflicts_with="source")],
        callback=lambda **kw: None,
    )
    r = run(cmd, ["f.txt", "--stdin"])
    assert r.exit_code == 2
    assert "'SOURCE' cannot be used with '--stdin'." in r.output


def test_attributes_are_tuples():
    o = click.Option(["--a"], requires="b", conflicts_with=["c", "d"])
    assert o.requires == ("b",)
    assert o.conflicts_with == ("c", "d")
    assert click.Option(["--q"]).requires == ()
    assert click.Option(["--q"]).conflicts_with == ()


def test_group_rules_apply_before_subcommand():
    @click.group()
    @click.option("--a", requires="b")
    @click.option("--b")
    def cli(a, b):
        click.echo("group")

    @cli.command()
    def sub():
        click.echo("sub")

    r = run(cli, ["--a=1", "sub"])
    assert r.exit_code == 2 and "'--a' requires '--b'." in r.output
    assert "sub\n" not in r.output


@pytest.mark.parametrize("kwarg", ["requires", "conflicts_with"])
def test_self_reference_is_type_error(kwarg):
    assert click.Option(["--a"], **{kwarg: "b"}).name == "a"
    with pytest.raises(TypeError):
        click.Option(["--a"], **{kwarg: "a"})


@pytest.mark.parametrize("kwarg", ["requires", "conflicts_with"])
def test_unknown_reference_is_type_error_even_if_unused(kwarg):
    cmd = make(click.option("--a", **{kwarg: "nope"}))
    r = run(cmd, [])
    assert isinstance(r.exception, TypeError)


def test_resilient_parsing_skips_checks():
    cmd = make(click.option("--a", requires="b"), click.option("--b"))
    ctx = cmd.make_context("x", ["--a=1"], resilient_parsing=True)
    assert ctx.params["a"] == "1"
    with pytest.raises(click.UsageError):
        cmd.make_context("x", ["--a=1"])
