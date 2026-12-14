import asyncio

import pytest

from tgub import cli


def subcommands():
    parser = cli.build_parser()
    action = next(a for a in parser._actions if a.dest == "cmd")
    return list(action.choices)


@pytest.mark.parametrize("cmd", [[]] + [[c] for c in subcommands()])
def test_help_works(cmd, capsys):
    with pytest.raises(SystemExit) as ex:
        cli.build_parser().parse_args(cmd + ["--help"])
    assert ex.value.code == 0
    assert "usage: tgub" in capsys.readouterr().out


def test_json_flag_either_side():
    p = cli.build_parser()
    assert p.parse_args(["--json", "me"]).json is True
    assert p.parse_args(["me", "--json"]).json is True
    assert p.parse_args(["me"]).json is False


def test_config_dir_override(monkeypatch, tmp_path):
    monkeypatch.setenv("TGUB_HOME", str(tmp_path))
    assert cli.config_dir() == tmp_path


def test_load_env_does_not_override(monkeypatch, tmp_path):
    env = tmp_path / ".env"
    env.write_text('# comment\nTGUB_TEST_A="from file"\nTGUB_TEST_B=file\n')
    monkeypatch.setenv("TGUB_TEST_B", "real")
    monkeypatch.delenv("TGUB_TEST_A", raising=False)
    cli.load_env([env, tmp_path / "missing"])
    assert cli.os.environ["TGUB_TEST_A"] == "from file"
    assert cli.os.environ["TGUB_TEST_B"] == "real"


def test_missing_credentials_exit_code(monkeypatch, tmp_path, capsys):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("TGUB_HOME", str(tmp_path))
    monkeypatch.delenv("TG_API_ID", raising=False)
    monkeypatch.delenv("TG_API_HASH", raising=False)
    args = cli.build_parser().parse_args(["--json", "me"])
    assert asyncio.run(cli.run(args)) == cli.EXIT_AUTH
    assert '"error": "not_configured"' in capsys.readouterr().out
