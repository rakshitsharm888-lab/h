from datetime import timedelta

import pytest

import click
from click.testing import CliRunner


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("45s", timedelta(seconds=45)),
        ("1h30m", timedelta(minutes=90)),
        ("90m", timedelta(minutes=90)),
        ("2d4h", timedelta(days=2, hours=4)),
        ("1d2h3m4s", timedelta(days=1, hours=2, minutes=3, seconds=4)),
        ("1D2H", timedelta(days=1, hours=2)),
        ("3m5s", timedelta(seconds=185)),
        ("90", timedelta(seconds=90)),
        ("0", timedelta()),
        ("0s", timedelta()),
        ("  5m \t", timedelta(minutes=5)),
    ],
)
def test_valid(text, expected):
    assert click.DURATION.convert(text, None, None) == expected


@pytest.mark.parametrize(
    "text",
    ["", "   ", "-5s", "+5s", "1.5h", "1h 30m", "5x", "h", "1h30", "1m1h", "1h1h",
     "5s1m", "١s", "١", "999999999999d", "9" * 30, "1w"],
)
def test_invalid(text):
    with pytest.raises(click.BadParameter) as e:
        click.DURATION.convert(text, None, None)
    assert e.value.message == f"{text!r} is not a valid duration."


def cli_with(**attrs):
    @click.command()
    @click.option("--t", **attrs)
    def cli(t):
        click.echo(repr(t))

    return cli


def test_cli_error_exit_code_and_help_metavar():
    cli = cli_with(type=click.DURATION)
    r = CliRunner().invoke(cli, ["--t", "soon"])
    assert r.exit_code == 2 and "'soon' is not a valid duration." in r.output
    assert "--t DURATION" in CliRunner().invoke(cli, ["--help"]).output


def test_bounds_inclusive():
    d = click.Duration(min=timedelta(seconds=10), max=timedelta(minutes=1))
    assert d.min == timedelta(seconds=10) and d.max == timedelta(minutes=1)
    assert d.convert("10s", None, None) == timedelta(seconds=10)
    assert d.convert("1m", None, None) == timedelta(minutes=1)


@pytest.mark.parametrize(
    ("bounds", "value", "message"),
    [
        ({"min": timedelta(minutes=90)}, "0s", "0s is shorter than the minimum 1h30m."),
        ({"max": timedelta(days=1)}, "90000s", "1d1h is longer than the maximum 1d."),
        ({"max": timedelta(seconds=59)}, "60", "1m is longer than the maximum 59s."),
        ({"min": timedelta(hours=25, seconds=1)}, "23h59m59s", "23h59m59s is shorter than the minimum 1d1h1s."),
    ],
)
def test_range_messages_are_canonical(bounds, value, message):
    r = CliRunner().invoke(cli_with(type=click.Duration(**bounds)), ["--t", value])
    assert r.exit_code == 2 and message in r.output


def test_min_above_max_rejected_but_equal_allowed():
    with pytest.raises(ValueError):
        click.Duration(min=timedelta(seconds=2), max=timedelta(seconds=1))
    same = click.Duration(min=timedelta(seconds=2), max=timedelta(seconds=2))
    assert same.convert("2", None, None) == timedelta(seconds=2)


def test_defaults_timedelta_and_string():
    r = CliRunner().invoke(cli_with(type=click.DURATION, default=timedelta(hours=1)), [])
    assert r.output == repr(timedelta(hours=1)) + "\n"
    r = CliRunner().invoke(cli_with(type=click.DURATION, default="2m"), [])
    assert r.output == repr(timedelta(minutes=2)) + "\n"


def test_timedelta_value_is_bounds_checked():
    d = click.Duration(max=timedelta(seconds=1))
    with pytest.raises(click.BadParameter):
        d.convert(timedelta(seconds=2), None, None)


def test_multiple_and_envvar():
    r = CliRunner().invoke(cli_with(type=click.DURATION, multiple=True), ["--t=1s", "--t=1m"])
    assert r.output == repr((timedelta(seconds=1), timedelta(minutes=1))) + "\n"
    r = CliRunner().invoke(cli_with(type=click.DURATION, envvar="WAIT"), [], env={"WAIT": "3h"})
    assert r.output == repr(timedelta(hours=3)) + "\n"


def test_info_dict():
    info = click.Duration(min=timedelta(minutes=1)).to_info_dict()
    assert info["name"] == "duration"
    assert info["min"] == 60 and type(info["min"]) is int
    assert info["max"] is None
    info = click.Duration(max=timedelta(days=1)).to_info_dict()
    assert info["max"] == 86400 and info["min"] is None
