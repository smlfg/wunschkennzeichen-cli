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
    run_cli,
    spec_with_first_response,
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
