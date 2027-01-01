# wunschkennzeichen-cli

Freie Wunschkennzeichen bei Kfz-Zulassungsstellen mit eKOL-WKZ suchen, beobachten und reservieren – per Ort oder Unterscheidungszeichen statt URL und `LICENSEIDENTIFIER`.

## Schnellstart

```bash
pipx install git+https://github.com/smlfg/wunschkennzeichen-cli
wunschkennzeichen stellen pader
wunschkennzeichen suche Paderborn "PB QA 7??" --limit 5
wunschkennzeichen frei Paderborn PB-QA700
wunschkennzeichen login
wunschkennzeichen reservieren Paderborn PB-QA700
```

`reservieren` zeigt vor dem Absenden Stelle, Kennzeichen, Gebühr und Anschrift und fragt `[j/N]`. Mit `N`, Enter oder Strg+D wird nichts gesendet; `--confirm` ist nur für Agenten ohne Terminal. Der Schnellstart reserviert gegen den Fake-Server bzw. bricht mit `N` ab; gegen eine echte Zulassungsstelle wird nie automatisch abgesendet.

## Befehle

`wunschkennzeichen stellen [SUCHWORT]` listet die mitgelieferten Zulassungsstellen. `stellen`, `suche`, `frei`, `watch` und `reservieren` akzeptieren einen Ort, Kreis, ein Unterscheidungszeichen oder einen Teilstring; Tippfehler werden toleriert, ein ähnlicher Fremdname gewinnt nicht. Bei Mehrdeutigkeit folgt im Terminal eine nummerierte Auswahl, ohne Terminal eine Liste mit Exit 2.

```bash
wunschkennzeichen stellen
wunschkennzeichen stellen aachen
wunschkennzeichen suche Paderborn "PB QA 7??"
wunschkennzeichen suche Paderborn "PB-QA7??" --limit 10
wunschkennzeichen suche Paderborn "PB QA 7??" --ziffern schnaps
wunschkennzeichen frei Paderborn "pb qa700"
```

Muster dürfen `?` und `*` enthalten, zum Beispiel `"PB QA 7??"` oder `"PB-QA7??"`. Zusätzliche Filter: `--art normal|elektro|saison|historisch|motorrad`, `--buchstaben gleich|auf|ab` (gleiche, aufsteigende, absteigende Buchstaben) und `--ziffern schnaps|auf|ab|symmetrisch|glatt|zwilling` (Schnapszahl, aufsteigend, absteigend, symmetrisch, glatte Zahl, Zwillinge). `--limit N` begrenzt die Ausgabe auf 1–100 Treffer (Standard 20). Clientseitige Filter greifen vor dem Limit.

`wunschkennzeichen watch STELLE MUSTER` merkt sich den Ausgangsstand unter `~/.local/state/wunschkennzeichen-cli` (Datei 0600, Ordner 0700) und meldet beim nächsten Aufruf nur neu frei gewordene Kennzeichen. Der erste Aufruf zeigt den Ausgangsstand. Für cron gedacht, höflich mit maximal einer Suche pro Aufruf und höchstens fünf Mustern.

## Reservieren und Daten

Eine Reservierung ist eine schreibende Aktion. Das Tool prüft zuerst die Verfügbarkeit, zeigt die Zusammenfassung und sendet erst nach `j` die Personendaten und die Bestätigung. Die Schritte nach der Personendaten-Seite sind im Fake-Server nachgebaut; gegen eine echte Zulassungsstelle wird nie automatisch abgesendet.

```bash
wunschkennzeichen login
wunschkennzeichen login --zeigen
wunschkennzeichen logout
wunschkennzeichen reservieren Paderborn PB-QA700
wunschkennzeichen reservieren Paderborn PB-QA700 --confirm
wunschkennzeichen reservieren Paderborn PB-QA700 --pdf reservierung.pdf
```

`login` speichert Vorname, Nachname, Geburtsdatum, Straße, Hausnummer, Postleitzahl und Ort in `~/.config/wunschkennzeichen-cli/person.json` mit Rechten 0600 (Ordner 0700). `login --zeigen` zeigt die Daten maskiert, `logout` löscht sie idempotent. `reservieren` ohne Terminal ist nur mit `--confirm` erlaubt; ohne Personendaten nennt der Fehler `wunschkennzeichen login`.

## Konfiguration

```bash
wunschkennzeichen config stelle Paderborn
wunschkennzeichen config zeigen
```

`config stelle` setzt die Standardstelle in `~/.config/wunschkennzeichen-cli/config.json` (0600, Ordner 0700). `XDG_CONFIG_HOME`, `XDG_STATE_HOME` und `HOME` werden respektiert.

Für Tests und Entwicklung überschreibt `WUNSCHKENNZEICHEN_BASE_URL` die Basis-URL der gewählten Stelle durch einen Fake-eKOL-Server. `WUNSCHKENNZEICHEN_HEUTE=JJJJ-MM-TT` macht datumsabhängige Ausgaben deterministisch. Personendaten für Agenten und Tests kommen aus `WKZ_VORNAME`, `WKZ_NACHNAME`, `WKZ_GEBURTSDATUM`, `WKZ_STRASSE`, `WKZ_HAUSNUMMER`, `WKZ_PLZ` und `WKZ_ORT`; sie überschreiben die Login-Config und gehören nie ins Repo oder in Logs.

## Ausgabe und Exit-Codes

Im Terminal ist die Ausgabe lesbar (Kennzeichen als `PB-QA 700`, Zählzeile `99 freie Kennzeichen (Kreis Paderborn, PB)`). Mit `--json` oder wenn stdout kein Terminal ist, steht genau ein JSON-Objekt auf stdout; Prompts und Fehler gehen auf stderr. `--json` gilt vor und nach dem Unterkommando.

| Code | Bedeutung |
|---|---|
| 0 | Erfolg, auch „keine Treffer“ der Quelle und ein mit `N` abgebrochener Reservierungsdialog. |
| 1 | Fachlicher Fehler: nicht frei, nicht gefunden, Backend-Meldung, Captcha, Cloudflare, Sitzungsfehler, unbekannte Seite. |
| 2 | Aufruf-/Eingabefehler: unbekannte oder mehrdeutige Stelle, ungültiges Muster/Kennzeichen, fehlende Argumente, `reservieren` ohne TTY und ohne `--confirm`. |
| 3 | Netz-/Quellfehler ohne HTTP-Antwort: DNS, Verbindung, TLS, Timeout. |
| 4 | Login/Voraussetzung fehlt: keine Personendaten für `reservieren`. |

Jeder Fehler nennt den nächsten Schritt; es gibt keine Tracebacks, auch nicht bei Strg+C oder EOF.

## Inoffiziell

Das Werkzeug nutzt die öffentliche HTML-Oberfläche der Zulassungsstellen, keine offizielle API. Änderungen an eKOL können es brechen. Live wurde nur lesend getestet (Suche und Personendatenformular); das Absenden und die Bestätigung sind synthetisch im Fake-Server. Captchas und Cloudflare werden nie umgangen, sondern mit Browser-URL gemeldet. Live höchstens eine Anfrage pro Sekunde, `--limit` höchstens 100, Watch höchstens fünf Muster.

## Entwicklung

Die Bedienbarkeit für Menschen ist als UX-Spec in [docs/UX.md](docs/UX.md) festgehalten. Vor jeder Codezeile muss `python3 tests/harness/ux_check.py . --spec-only` grün sein; nach dem Bau prüfen `python3 tests/harness/ux_check.py .` und `python3 tests/harness/ux_session.py .` alle Sitzungen und Formularschritte gegen den Fake-Server. Die Akzeptanztests liegen unter `tests/acceptance/`. `tests/harness/` wird unverändert übernommen und nie abgeschwächt.

## Verifikation

Offline-Gate (pytest unit/acceptance/harness, pii_guard), JSON-Verdict auf stdout:

```bash
python3 scripts/verify_gate.py
```

Git-Hook aktivieren: `git config core.hooksPath .githooks`

## Lizenz

MIT, Copyright smlfg. Siehe [LICENSE](LICENSE).
