"""Auswahl per menschlichem Namen statt technischem Slug.

Die Stellen werden über Ort, Kreis, Anzeigename oder Unterscheidungszeichen
gefunden. Teiltreffer und Tippfehler sind erlaubt, ein ähnlicher Fremdname
darf aber nicht vor der passenden Stelle gewinnen.
"""

from __future__ import annotations

from conftest import (
    FakeServer,
    REPO,
    assert_next_step,
    assert_no_traceback,
    combined,
    make_env,
    parse_json_stdout,
    run_cli,
    run_pty,
    ux_spec,
)


def test_menschlicher_name_und_teiltreffer(home):
    env = make_env(None, home)
    for suchwort in ("Paderborn", "pader", "Büren", "PB"):
        result = run_cli(["stellen", suchwort, "--json"], env)
        assert result.returncode == 0, combined(result)
        data = parse_json_stdout(result)
        assert [stelle["name"] for stelle in data["stellen"]] == ["Kreis Paderborn"]


def test_typfehler_toleriert(home):
    env = make_env(None, home)
    result = run_cli(["stellen", "Paderbon", "--json"], env)
    assert result.returncode == 0, combined(result)
    data = parse_json_stdout(result)
    assert data["stellen"][0]["name"] == "Kreis Paderborn"


def test_aehnlicher_fremdname_gewinnt_nicht(home):
    env = make_env(None, home)
    result = run_cli(["stellen", "Peine", "--json"], env)
    assert result.returncode == 0, combined(result)
    data = parse_json_stdout(result)
    namen = [stelle["name"] for stelle in data["stellen"]]
    assert namen == ["Landkreis Peine"]
    assert "Kreis Paderborn" not in namen


def test_mehrdeutig_ohne_tty_exit_2_mit_kandidaten(home):
    env = make_env(None, home)
    result = run_cli(["suche", "kreis", "PB QA 7??", "--json"], env)
    text = combined(result)
    assert result.returncode == 2, text
    data = parse_json_stdout(result)
    assert data["ok"] is False
    for name in ("Kreis Coesfeld", "Kreis Düren", "Kreis Paderborn"):
        assert name in text
    assert_next_step(result)
    assert_no_traceback(result)


def test_mehrdeutig_im_tty_nummerierte_auswahl(home):
    with FakeServer(ux_spec(), REPO) as server:
        env = make_env(server, home)
        result = run_pty(
            ["suche", "kreis", "PB QA 7??", "--limit", "1"],
            env,
            wait_for="Stelle wählen",
            inputs=["3"],
        )
    assert result.returncode == 0, result.output
    assert "1)" in result.output
    assert "Stelle wählen" in result.output
    assert "Kreis Paderborn" in result.output
    assert "PB-QA 700" in result.output


def test_unbekannte_stelle_exit_2_mit_vorschlag(home):
    env = make_env(None, home)
    result = run_cli(["frei", "Nirgendwo", "PB-QA700", "--json"], env)
    text = combined(result)
    assert result.returncode == 2, text
    data = parse_json_stdout(result)
    assert data["ok"] is False
    assert "nicht gefunden" in text
    assert "Paderborn" in text
    assert_next_step(result)
    assert_no_traceback(result)
