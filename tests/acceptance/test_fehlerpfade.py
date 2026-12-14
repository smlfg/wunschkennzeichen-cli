"""„Nicht gefunden“ hat viele Gesichter – alle enden mit Exit 1.

Das Werkzeug hat keinen Detailabruf per Kennung. Geprüft wird deshalb der
Hauptabruf (Suche) in den Formen, die der echte Dienst liefern kann:
404, 410, 302-Redirect und 200 mit Inhalt, der keine Trefferliste ist.
"""

from __future__ import annotations

import pytest

from conftest import (
    FakeServer,
    REPO,
    assert_next_step,
    assert_no_traceback,
    combined,
    make_env,
    parse_json_stdout,
    run_cli,
    spec_with_first_response,
    spec_with_result,
    ux_spec,
)

NICHT_GEFUNDEN = "tests/fixtures/acceptance/nicht_gefunden.html"


@pytest.mark.parametrize(
    "status,content_type",
    [
        (404, "text/html; charset=utf-8"),
        (410, "text/html; charset=utf-8"),
        (302, "text/html; charset=utf-8"),
        (200, "text/html; charset=utf-8"),
    ],
    ids=["404", "410", "302-redirect", "200-falscher-inhalt"],
)
def test_suche_hauptabruf_nicht_gefunden(status, content_type, home):
    spec = spec_with_first_response(NICHT_GEFUNDEN, status, content_type)
    with FakeServer(spec, REPO) as server:
        env = make_env(server, home)
        result = run_cli(["suche", "Paderborn", "PB QA 7??", "--json"], env)

    text = combined(result)
    assert result.returncode == 1, text
    assert "nicht gefunden" in text.lower()
    assert_next_step(result)
    assert_no_traceback(result)


def test_frei_hauptabruf_nicht_gefunden(home):
    spec = spec_with_first_response(NICHT_GEFUNDEN, 404)
    with FakeServer(spec, REPO) as server:
        env = make_env(server, home)
        result = run_cli(["frei", "Paderborn", "PB-QA700", "--json"], env)

    text = combined(result)
    assert result.returncode == 1, text
    assert "nicht gefunden" in text.lower()
    assert_next_step(result)
    assert_no_traceback(result)


def test_captcha_stelle_exit_1_mit_browser_url(home):
    env = make_env(None, home)
    result = run_cli(["suche", "Leipzig", "L AB 1??", "--json"], env)
    text = combined(result)
    assert result.returncode == 1, text
    data = parse_json_stdout(result)
    assert data["ok"] is False
    assert "https://kennzeichen.leipzig.de/wkz/" in text
    assert_next_step(result)
    assert_no_traceback(result)


def test_cloudflare_stelle_exit_1_mit_browser_url(home):
    env = make_env(None, home)
    result = run_cli(["suche", "Wuppertal", "W AB 1??", "--json"], env)
    text = combined(result)
    assert result.returncode == 1, text
    data = parse_json_stdout(result)
    assert data["ok"] is False
    assert "https://wkz.wuppertal.de/wkz/" in text
    assert_next_step(result)
    assert_no_traceback(result)


def test_quelle_lehnt_kennzeichen_ab_exit_2_mit_kurzer_meldung(home):
    spec = spec_with_result("tests/fixtures/live/p-06-invalid-SS12.html")
    with FakeServer(spec, REPO) as server:
        env = make_env(server, home)
        result = run_cli(["suche", "Paderborn", "PB AB 1*", "--json"], env)

    text = combined(result)
    assert result.returncode == 2, text
    data = parse_json_stdout(result)
    assert data["ok"] is False
    assert "SS" in text
    assert "Hinweise Bitte tragen Sie die Buchstaben" not in text
    assert_next_step(result)
    assert_no_traceback(result)


def test_ungueltiger_filterwert_exit_2_ohne_anfrage(home):
    with FakeServer(ux_spec(), REPO) as server:
        env = make_env(server, home)
        result = run_cli(
            ["suche", "Paderborn", "PB QA 7??", "--ziffern", "quatsch", "--json"],
            env,
        )
        anfragen = list(server.requests)

    text = combined(result)
    assert result.returncode == 2, text
    assert anfragen == []
    assert "schnaps" in text
    assert_next_step(result)
    assert_no_traceback(result)


def test_limit_null_exit_2_ohne_anfrage(home):
    with FakeServer(ux_spec(), REPO) as server:
        env = make_env(server, home)
        result = run_cli(
            ["suche", "Paderborn", "PB QA 7??", "--limit", "0", "--json"], env
        )
        anfragen = list(server.requests)

    text = combined(result)
    assert result.returncode == 2, text
    assert anfragen == []
    assert_next_step(result)
    assert_no_traceback(result)


def test_fuenf_ziffern_lokal_exit_2_ohne_anfrage(home):
    with FakeServer(ux_spec(), REPO) as server:
        env = make_env(server, home)
        result = run_cli(["frei", "Paderborn", "PB-QA12345", "--json"], env)
        anfragen = list(server.requests)

    text = combined(result)
    assert result.returncode == 2, text
    assert anfragen == []
    assert_next_step(result)
    assert_no_traceback(result)
