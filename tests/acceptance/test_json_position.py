"""--json gilt vor und nach dem Unterkommando, auch im TTY."""

from __future__ import annotations

import pytest

from conftest import (
    CREDENTIALS,
    FakeServer,
    REPO,
    make_env,
    parse_json_stdout,
    parse_json_text,
    run_cli,
    run_pty,
    ux_spec,
)

CASES = [
    ("stellen", ["stellen", "pader"], {}),
    ("suche", ["suche", "Paderborn", "PB QA 7??", "--limit", "2"], {}),
    ("frei", ["frei", "Paderborn", "PB-QA700"], {}),
    ("watch", ["watch", "Paderborn", "PB QA 7??"], {}),
    ("config_stelle", ["config", "stelle", "Paderborn"], {}),
    ("config_zeigen", ["config", "zeigen"], {}),
    ("login_zeigen", ["login", "--zeigen"], {}),
    ("logout", ["logout"], {}),
    ("reservieren", ["reservieren", "Paderborn", "PB-QA700", "--confirm"], CREDENTIALS),
]


@pytest.mark.parametrize(
    "name,args,extra",
    CASES,
    ids=[case[0] for case in CASES],
)
def test_json_vor_und_nach_dem_unterkommando(name, args, extra, home):
    with FakeServer(ux_spec(), REPO) as server:
        env = make_env(server, home, extra)
        vorne = run_cli(["--json", *args], env)
        hinten = run_cli([*args, "--json"], env)

    for result in (vorne, hinten):
        data = parse_json_stdout(result)
        assert isinstance(data, dict)
        assert data.get("befehl"), (name, result.stdout, result.stderr)


def test_json_im_tty_beide_stellungen(home):
    with FakeServer(ux_spec(), REPO) as server:
        env = make_env(server, home)
        vorne = run_pty(["--json", "suche", "Paderborn", "PB QA 7??", "--limit", "2"], env)
        hinten = run_pty(["suche", "Paderborn", "PB QA 7??", "--limit", "2", "--json"], env)

    for result in (vorne, hinten):
        assert result.returncode == 0, result.output
        data = parse_json_text(result.output)
        assert data.get("befehl") == "suche"
        assert len(data.get("treffer", [])) == 2
