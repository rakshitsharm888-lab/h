import pytest

import click
from click.testing import CliRunner


def make(*params):
    def callback(**kw):
        click.echo(repr(sorted(kw.items())))

    return click.Command("x", params=list(params), callback=callback)


def O(name, **kw):
    return click.Option([f"--{name}"], **kw)


def values(cmd, args, **kw):
    r = CliRunner().invoke(cmd, args, **kw)
    assert r.exit_code == 0, (r.output, r.exception)
    return r.output.strip()


def pairs(**kw):
    return repr(sorted(kw.items()))


@pytest.mark.parametrize("declared_first", ["host", "read"])
@pytest.mark.parametrize("args", [[], ["--host=h"]])
def test_independent_of_declaration_order(declared_first, args):
    host = O("host", default="local")
    read = O("read", default_from="host", default="own")
    params = [host, read] if declared_first == "host" else [read, host]
    expected = "h" if args else "local"
    assert values(make(*params), args) == pairs(host=expected, read=expected)


def test_independent_of_command_line_order():
    cmd = make(O("a"), O("b", default_from="a"), O("c"))
    assert values(cmd, ["--c=3", "--a=1"]) == pairs(a="1", b="1", c="3")


def test_chain_declared_backwards():
    cmd = make(O("c", default_from="b"), O("b", default_from="a"), O("a", default="z"))
    assert values(cmd, []) == pairs(a="z", b="z", c="z")


@pytest.mark.parametrize("how", ["cli", "env", "map"])
def test_stronger_sources_win(how):
    cmd = make(O("a", default="A"), O("b", default_from="a", envvar="BEE"))
    args = ["--b=cli"] if how == "cli" else []
    kw = {"cli": {}, "env": {"env": {"BEE": "env"}}, "map": {"default_map": {"b": "map"}}}[how]
    assert values(cmd, args, **kw) == pairs(a="A", b=how)


def test_auto_envvar_wins():
    cmd = make(O("a", default="A"), O("b", default_from="a"))
    assert values(cmd, [], auto_envvar_prefix="P", env={"P_B": "env"}) == pairs(a="A", b="env")


def test_none_falls_back_to_own_default():
    cmd = make(O("a"), O("b", default_from="a", default="own"))
    assert values(cmd, []) == pairs(a=None, b="own")


@pytest.mark.parametrize(("typ", "text", "value"), [(int, "0", 0), (str, "", "")])
def test_falsy_values_are_inherited(typ, text, value):
    cmd = make(O("a", type=typ), O("b", type=typ, default_from="a", default=typ(7)))
    assert values(cmd, [f"--a={text}"]) == pairs(a=value, b=value)


def test_own_callable_default_not_called_when_inheriting():
    calls = []
    cmd = make(O("a"), O("b", default_from="a", default=lambda: calls.append(1) or "own"))
    assert values(cmd, ["--a=1"]) == pairs(a="1", b="1")
    assert calls == []
    assert values(cmd, []) == pairs(a=None, b="own")
    assert calls


def test_conversion_callback_and_source():
    seen = []

    def double(ctx, param, value):
        seen.append(ctx.get_parameter_source("b"))
        return value * 2

    cmd = make(O("a", callback=lambda c, p, v: v + "0"), O("b", type=int, default_from="a", callback=double))
    assert values(cmd, ["--a=2"]) == pairs(a="20", b=40)
    assert seen == [click.ParameterSource.DEFAULT]


def test_conversion_error_on_inherited_value():
    cmd = make(O("a"), O("b", type=int, default_from="a"))
    r = CliRunner().invoke(cmd, ["--a=zz"])
    assert r.exit_code == 2 and "--b" in r.output


def test_required_satisfied_by_inherited_value():
    cmd = make(O("a"), O("b", default_from="a", required=True))
    assert values(cmd, ["--a=1"]) == pairs(a="1", b="1")
    r = CliRunner().invoke(cmd, [])
    assert r.exit_code == 2 and "Missing option '--b'" in r.output


def test_argument_target_and_attribute():
    arg = click.Argument(["src"])
    out = O("dest", default_from="src")
    assert out.default_from == "src" and O("q").default_from is None
    assert values(make(out, arg), ["f"]) == pairs(src="f", dest="f")


def test_eager_help_still_works_with_missing_required():
    cmd = make(O("a", required=True), O("b", default_from="a"))
    r = CliRunner().invoke(cmd, ["--help"])
    assert r.exit_code == 0 and "--b" in r.output


@pytest.mark.parametrize("kw", [{"default_from": "b"}, {"default_from": "a", "prompt": True}])
def test_construction_errors(kw):
    assert O("b", default_from="a").default_from == "a"
    with pytest.raises(TypeError, match="default_from"):
        O("b", **kw)


@pytest.mark.parametrize(
    "params",
    [
        [("b", {"default_from": "nope"})],
        [("a", {"expose_value": False}), ("b", {"default_from": "a"})],
        [("a", {"default_from": "b"}), ("b", {"default_from": "a"})],
    ],
)
def test_parse_errors(params):
    cmd = make(*[O(n, **kw) for n, kw in params])
    r = CliRunner().invoke(cmd, [])
    assert isinstance(r.exception, TypeError)
    assert "default_from" in str(r.exception)
