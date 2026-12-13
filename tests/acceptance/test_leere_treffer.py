"""Leere Trefferliste ist eine Behauptung.

Fall (a): Die Quelle sagt ausdrücklich „keine freien Kennzeichen“ → Exit 0,
``anzahl`` 0. Fall (b): Ein Quellhinweis steht im 200-Body statt einer
Trefferliste (Backend-Ausfall) → Fehler-Exit, nie ``anzahl`` 0. Das gilt auch
für Watch.
"""

from __future__ import annotations

import re

from conftest import (
    FakeServer,
    REPO,
    assert_next_step,
    assert_no_traceback,
    combined,
    make_env,
    parse_json_stdout,
    run_cli,
    spec_with_result,
    ux_spec,
)

KEINE_TREFFER = "tests/fixtures/live/pb-taken-result.html"
QUELLHINWEIS = "tests/fixtures/live/pe-result.html"


def test_suche_echte_keine_treffer_seite(home):
    spec = spec_with_result(KEINE_TREFFER)
    with FakeServer(spec, REPO) as server:
        env = make_env(server, home)
        result = run_cli(["suche", "Paderborn", "PB QA 7??", "--json"], env)

    assert result.returncode == 0, combined(result)
    data = parse_json_stdout(result)
    assert data["anzahl"] == 0
    assert data["treffer"] == []


def test_watch_echte_keine_treffer_seite(home):
    spec = spec_with_result(KEINE_TREFFER)
    with FakeServer(spec, REPO) as server:
        env = make_env(server, home)
        result = run_cli(["watch", "Paderborn", "PB QA 7??", "--json"], env)

    assert result.returncode == 0, combined(result)
    data = parse_json_stdout(result)
    assert data["anzahl"] == 0
    assert data["neu"] == []


def test_suche_quellhinweis_statt_treffer_ist_fehler(home):
    spec = spec_with_result(QUELLHINWEIS)
    with FakeServer(spec, REPO) as server:
        env = make_env(server, home)
        result = run_cli(["suche", "Paderborn", "PB QA 7??", "--json"], env)

    text = combined(result)
    assert result.returncode != 0, text
    data = parse_json_stdout(result)
    assert data.get("ok") is not True
    assert data.get("anzahl") != 0
    assert_next_step(result)
    assert_no_traceback(result)


def test_watch_quellhinweis_meldet_nicht_keine_neuen(home):
    spec = spec_with_result(QUELLHINWEIS)
    with FakeServer(spec, REPO) as server:
        env = make_env(server, home)
        result = run_cli(["watch", "Paderborn", "PB QA 7??", "--json"], env)

    text = combined(result)
    assert result.returncode != 0, text
    assert not re.search(r"keine neuen", text, re.IGNORECASE)
    data = parse_json_stdout(result)
    assert data.get("ok") is not True
    assert data.get("anzahl") != 0
    assert_next_step(result)


def test_ungueltige_kombination_lokal_ohne_anfrage(home):
    with FakeServer(ux_spec(), REPO) as server:
        env = make_env(server, home)
        result = run_cli(["frei", "Paderborn", "PB SS 12", "--json"], env)
        anfragen = list(server.requests)

    text = combined(result)
    assert result.returncode == 2, text
    assert anfragen == []
    assert "SS" in text
    assert_next_step(result)
    assert_no_traceback(result)
