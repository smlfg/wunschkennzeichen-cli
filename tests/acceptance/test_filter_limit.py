"""Clientseitiger Filter vor --limit, Folgeseiten werden nachgeladen.

Die Paderborner Quelle deckelt bei 100 und liefert im Live-Betrieb keine
Folgeseite. Für den generischen Fall einer Ergebnisliste mit „nächste Seite“
liegen zwei Akzeptanz-Fixtures bereit. Auf Seite 1 liegen weniger passende
Treffer als das Limit; erst nach dem Nachladen von Seite 2 sind es genug.
"""

from __future__ import annotations

import re

from conftest import (
    FakeServer,
    REPO,
    Route,
    make_env,
    parse_json_stdout,
    run_cli,
    spec_with_result,
)

SEITE1 = "tests/fixtures/acceptance/seite1.html"
SEITE2 = "tests/fixtures/acceptance/seite2.html"


def _zweiseiten_spec():
    return spec_with_result(
        SEITE1,
        extra_routes=[
            Route(
                method="GET",
                path="/controller;jsessionid=R5",
                response=SEITE2,
                status=200,
                content_type="text/html; charset=utf-8",
            ),
            Route(
                method="POST",
                path="/controller;jsessionid=R5",
                response=SEITE2,
                status=200,
                content_type="text/html; charset=utf-8",
            ),
        ],
    )


def test_limit_laedt_folgeseite_nach(home):
    spec = _zweiseiten_spec()
    with FakeServer(spec, REPO) as server:
        env = make_env(server, home)
        result = run_cli(
            ["suche", "Paderborn", "*", "--limit", "5", "--json"],
            env,
        )
        pages = [record.path for record in server.requests]

    assert result.returncode == 0, result.stdout + result.stderr
    data = parse_json_stdout(result)
    werte = [treffer["wert"] for treffer in data["treffer"]]
    assert len(werte) == 5
    assert len(set(werte)) == 5
    assert "/controller;jsessionid=R5" in pages


def test_filter_vor_limit_ueber_zwei_seiten(home):
    spec = _zweiseiten_spec()
    with FakeServer(spec, REPO) as server:
        env = make_env(server, home)
        result = run_cli(
            ["suche", "Paderborn", "PB-QA 8?7", "--limit", "3", "--json"],
            env,
        )
        pages = [record.path for record in server.requests]

    assert result.returncode == 0, result.stdout + result.stderr
    data = parse_json_stdout(result)
    werte = [treffer["wert"] for treffer in data["treffer"]]
    assert len(werte) == 3
    assert len(set(werte)) == 3
    assert all(re.fullmatch(r"PB-QA8[0-9]7", wert) for wert in werte), werte
    assert "/controller;jsessionid=R5" in pages
