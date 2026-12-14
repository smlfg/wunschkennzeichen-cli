# UX-Gate-Bericht

- Datum: 2026-12-14
- Tool: `wunschkennzeichen`
- Repo: `smlfg/wunschkennzeichen-cli`
- Harness unverändert (`tests/harness/`).

## Ergebnis

| Lauf | Befehl | Exit-Code | Ergebnis |
|---|---|---|---|
| Statisch + Sitzungen | `python3 tests/harness/ux_check.py . --report scratch/ux_check.md` | 0 | PASS |
| Frisches venv + Sitzungen | `python3 tests/harness/ux_session.py . --report scratch/ux_session.md` | 0 | PASS |

`pytest -q` → 92 passed.

## ux_check.py

| ID | Ergebnis | Befund |
|---|---|---|
| UX00 | PASS | 45 Request(s) am Fake-Server, keine Fremdverbindung |
| UX01 | PASS | docs/UX.md: 5 Sitzungen, 3 formsteps |
| UX02 | PASS | Credential-Env WKZ_GEBURTSDATUM, WKZ_HAUSNUMMER, WKZ_NACHNAME, WKZ_ORT, WKZ_PLZ, WKZ_STRASSE, WKZ_VORNAME über `login` |
| UX03 | PASS | --help, --version und 8 Unterkommandos mit Exit 0 |
| UX04 | PASS | 8 Unterkommandos ohne Pflicht-Option statt positional |
| UX05 | PASS | 5 Sitzungen ohne JSON/Traceback im TTY |
| UX06 | PASS | Schnellstart: 5 Tool-Befehle, Installation passt |
| UX07 | PASS | 1 schreibende Sitzung(en) mit [j/N] |
| UX08 | PASS | alle formsteps in Reihenfolge und mit allen Feldern gesendet |
| UX09 | PASS | 1 schreibende Sitzung(en): Voraussetzungen vor [j/N] und Login-Felder vollständig |

## ux_session.py

| Sitzung | Lauf | Ergebnis | Befund |
|---|---|---|---|
| Installation und Login | 1 | PASS | OK |
| Zulassungsstelle per Ort finden | 1 | PASS | OK |
| Freie Kennzeichen nach Muster suchen | 1 | PASS | OK |
| Konkrete Kombination prüfen | 1 | PASS | OK |
| Kennzeichen reservieren | a (N) | PASS | OK |
| Kennzeichen reservieren | b (j) | PASS | OK |
