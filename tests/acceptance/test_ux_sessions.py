"""Akzeptanztests für die Sitzungen aus docs/UX.md."""

from __future__ import annotations

from conftest import (
    CREDENTIALS,
    FakeServer,
    REPO,
    make_env,
    run_pty,
    ux_spec,
)


def test_installation_und_login(home):
    with FakeServer(ux_spec(), REPO) as server:
        env = make_env(server, home)
        result = run_pty(
            ["login"],
            env,
            inputs=[
                "Erika",
                "Mustermann",
                "01.01.1970",
                "Musterweg",
                "1",
                "12345",
                "Musterstadt",
            ],
        )
    assert result.returncode == 0, result.output
    assert "Personendaten gespeichert" in result.output
    assert "person.json" in result.output
    person = home / ".config" / "wunschkennzeichen-cli" / "person.json"
    assert person.is_file()
    assert oct(person.stat().st_mode & 0o777) == "0o600"


def test_stelle_per_ort_finden(home):
    with FakeServer(ux_spec(), REPO) as server:
        env = make_env(server, home)
        result = run_pty(["stellen", "pader"], env)
    assert result.returncode == 0, result.output
    assert "Kreis Paderborn" in result.output
    assert "PB, BÜR" in result.output


def test_freie_kennzeichen_nach_muster_suchen(home):
    with FakeServer(ux_spec(), REPO) as server:
        env = make_env(server, home)
        result = run_pty(
            ["suche", "Paderborn", "PB QA 7??", "--limit", "5"],
            env,
        )
    assert result.returncode == 0, result.output
    assert "Stelle: Kreis Paderborn (PB)" in result.output
    assert "99 freie Kennzeichen" in result.output
    for kennzeichen in ("PB-QA 700", "PB-QA 701", "PB-QA 704"):
        assert kennzeichen in result.output


def test_konkrete_kombination_pruefen(home):
    with FakeServer(ux_spec(), REPO) as server:
        env = make_env(server, home)
        result = run_pty(["frei", "Paderborn", "PB-QA700"], env)
    assert result.returncode == 0, result.output
    assert "PB-QA 700 ist frei" in result.output
    assert "Kreis Paderborn" in result.output


def test_kennzeichen_reservieren(home):
    with FakeServer(ux_spec(), REPO) as server:
        env = make_env(server, home, CREDENTIALS)
        result = run_pty(
            ["reservieren", "Paderborn", "PB-QA700"],
            env,
            wait_for="[j/N]",
            inputs=["j"],
        )
        sent = [step_id for step_id, _record in server.sent_formsteps()]
    assert result.returncode == 0, result.output
    assert "Reservierung bestätigt" in result.output
    assert "PB-2026-000123" in result.output
    assert "Gültig bis: 13.03.2027" in result.output
    assert sent == [
        "treffer_waehlen",
        "personendaten_senden",
        "reservierung_bestaetigen",
    ]


def test_reservierung_mit_n_sendet_nichts(home):
    with FakeServer(ux_spec(), REPO) as server:
        env = make_env(server, home, CREDENTIALS)
        result = run_pty(
            ["reservieren", "Paderborn", "PB-QA700"],
            env,
            wait_for="[j/N]",
            inputs=["N"],
        )
        sent = [step_id for step_id, _record in server.sent_formsteps()]
    assert result.returncode == 0, result.output
    assert sent == ["treffer_waehlen"]
