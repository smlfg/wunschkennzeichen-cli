# Interface: wunschkennzeichen

Befehl im PATH: `wunschkennzeichen`. Aufruf:

```text
wunschkennzeichen [--json] <unterkommando> [argumente] [optionen]
```

Globale Optionen gelten an jeder Stelle: `wunschkennzeichen --json suche …` und `wunschkennzeichen suche … --json` liefern beide genau ein JSON-Objekt auf stdout. In Unterparsern wird `--json` mit `default=argparse.SUPPRESS` definiert, damit der globale Wert nicht überschrieben wird. `--help` und `--version` enden mit Exit 0.

## Unterkommandos

### `stellen [SUCHWORT]`

Listet die mitgelieferten Zulassungsstellen. Ohne Suchwort alle. Suchwort kann Ort, Kreis, Name oder Unterscheidungszeichen sein; Groß-/Kleinschreibung und Umlaute sind egal, Tippfehler werden toleriert. Ein ähnlicher Fremdname darf keinen Treffer liefern („Peine“ ≠ „Paderborn“).

- Treffer: Liste mit Name, Unterscheidungszeichen und Host, z. B. `Kreis Paderborn (PB, BÜR) – ekol.kreis-paderborn.de/wkz/`.
- Kein Treffer: Exit 2 mit Vorschlägen und nächstem Schritt.
- Mehrere Treffer: ohne Terminal Liste und Exit 0; im Terminal nummerierte Auswahl, wenn ein folgender Befehl eine Stelle braucht.

### `suche STELLE MUSTER [optionen]`

Sucht freie Kennzeichen nach einem Muster.

- `STELLE`: Ort, Kreis, Name oder Unterscheidungszeichen (z. B. `Paderborn`, `pb`).
- `MUSTER`: Kombination mit `?` und `*`, z. B. `"PB QA 7??"`, `PB-QA7??`, `"AB 1*"`. Ohne Unterscheidungszeichen gilt der Standard der Stelle (`config stelle` oder erste Stelle).
- `--art normal|elektro|saison|historisch|motorrad` (Standard `normal`).
- `--buchstaben gleich|auf|ab` (gleiche, aufsteigende, absteigende Buchstaben).
- `--ziffern schnaps|auf|ab|symmetrisch|glatt|zwilling` (Schnapszahl, aufsteigend, absteigend, symmetrisch, glatte Zahl, Zwillinge).
- `--limit N`: höchstens N Treffer in der Ausgabe. Standard 20, erlaubt 1–100. `--limit 0` ist ungültig (Exit 2).

Ausgabe Text: Stelle, Zählzeile, durchnummerierte Kennzeichen in natürlicher Schreibweise. Bei 100 Treffern der Quelle lautet die Zählzeile „mindestens 100 frei – Muster verfeinern“. Bei ausdrücklich „keine Treffer“ der Quelle: `0 freie Kennzeichen`, Exit 0.

Clientseitige Filter (Musterprüfung, Entfernen von Doppeln) laufen vor `--limit`. Bietet die Ergebnisliste eine Folgeseite an (Link oder Button „nächste Seite“, `rel="next"` oder `ACTION_WKZLISTPAGE_NEXT`), lädt das Tool sie nach, bis `--limit` passende Treffer erreicht sind oder die Quelle endet. Die Paderborner eKOL-Liste ist bei 100 gedeckelt und liefert keine Folgeseite.

### `frei STELLE KENNZEICHEN`

Prüft genau eine Kombination. `KENNZEICHEN` in natürlicher Schreibweise (`PB-QA 700`, `pb qa700`, `PB-QA700`).

- frei: `PB-QA 700 ist frei (Kreis Paderborn, PB)`, Exit 0.
- nicht frei: `PB-QA 700 ist nicht frei (Kreis Paderborn, PB)`, Exit 1.
- Ungültige Länge, verbotene Buchstabenkombination oder fünf Ziffern: lokale Prüfung, Exit 2 mit der Regel der Instanz; keine Anfrage an die Quelle.

### `watch STELLE MUSTER [optionen]`

Wie `suche`, aber mit Zustand. Der erste Aufruf speichert den Ausgangsstand und meldet ihn. Folgende Aufrufe melden nur neu frei gewordene Kennzeichen. Zustand: `~/.local/state/wunschkennzeichen-cli/` (Ordner 0700, Dateien 0600), `XDG_STATE_HOME` wird respektiert. Maximal eine Suche pro Aufruf, höchstens fünf beobachtete Muster.

Optionen wie `suche` außer `--limit` (Watch meldet alle neuen Treffer, höchstens 100). Ein Quellhinweis statt Ergebnissen ist ein Fehler und darf nie als „keine neuen“ gemeldet werden.

### `login [--zeigen]`, `logout`

`login` fragt interaktiv nach Vorname, Nachname, Geburtsdatum (`TT.MM.JJJJ`), Straße, Hausnummer, Postleitzahl und Ort. Speichert in `~/.config/wunschkennzeichen-cli/person.json` (Datei 0600, Ordner 0700), `XDG_CONFIG_HOME` wird respektiert. Gibt keine Personendaten unmaskiert aus.

`login --zeigen` zeigt die gespeicherten Daten maskiert (z. B. `E*** M********`, `01.01.****`). `logout` löscht die Datei idempotent (Exit 0 auch ohne Datei). Fehlt bei `login` die Eingabe (Strg+D/EOF), endet der Befehl ohne Traceback mit Exit 2 und dem Hinweis, `login` erneut zu starten.

### `reservieren STELLE KENNZEICHEN [--confirm] [--pdf DATEI]`

Schreibende Aktion. Reihenfolge:

1. Stelle auflösen und Verfügbarkeit prüfen. Nicht frei: Exit 1.
2. Personendaten aus Config oder `credential_env` laden. Fehlen sie: Exit 4 mit „Personendaten fehlen – `wunschkennzeichen login` ausführen“.
3. Zusammenfassung zeigen: Stelle, Kennzeichen, Gebühr laut Seite, Name und Anschrift.
4. Im Terminal fragen: `Reservierung verbindlich? [j/N]`. `N`, Enter oder Strg+D senden nichts (Exit 0, keine Änderung). Erst `j` sendet Personendaten, Zusammenfassung und Bestätigung bis zum letzten Formschritt.
5. Ergebnis: Reservierungsnummer und Gültigkeit laut Seite. Bietet die Seite eine PDF an, speichert `--pdf DATEI` sie.

Ohne Terminal ist nur `--confirm` erlaubt; ohne `--confirm` Exit 2. `--confirm` ersetzt nur die `[j/N]`-Frage, nicht die Login-Daten. Gegen eine echte Stelle wird nie automatisch abgesendet; der schreibende Pfad ist für den Fake-Server gedacht.

### `config stelle STELLE`, `config zeigen`

`config stelle STELLE` setzt die Standardstelle in `~/.config/wunschkennzeichen-cli/config.json` (0600, Ordner 0700). `config zeigen` zeigt die aktuelle Konfiguration ohne Personendaten. Unbekannte Stelle: Exit 2 mit Vorschlägen.

## Exit-Codes

| Code | Bedeutung |
|---|---|
| 0 | Erfolg. Auch „keine Treffer“ der Quelle (`anzahl` 0) und ein mit `N` abgebrochener Reservierungsdialog. |
| 1 | Fachlicher Fehler: „nicht gefunden“ (404, 410, 3xx-Redirect, 200 mit falschem Inhalt oder falschem Inhaltstyp), „nicht frei“, Backend-Meldung der Quelle, Captcha, Cloudflare, Sitzungsfehler, unbekannte Seite. |
| 2 | Aufruf-/Eingabefehler: unbekannte oder mehrdeutige Stelle ohne Terminal, ungültiges Muster/Kennzeichen, ungültiger Filterwert, fehlende Argumente, `reservieren` ohne TTY und ohne `--confirm`. |
| 3 | Netz-/Quellfehler ohne HTTP-Antwort: DNS, Verbindung, TLS, Timeout. |
| 4 | Login/Voraussetzung fehlt: keine Personendaten für `reservieren`, fehlgeschlagener Login. |

Jeder Fehler nennt den nächsten Schritt. Keine Tracebacks, auch nicht bei Strg+C oder EOF. HTTP-Status wird vor dem Parsen geprüft; jede Fehlerklasse hat genau einen Exit-Code.

## Ausgabeformat

- **Text** (Standard im Terminal): lesbare Zeilen, Kennzeichen als `PB-QA 700`, Zählzeile z. B. `99 freie Kennzeichen (Kreis Paderborn, PB)`. Kein JSON am Terminalanfang.
- **JSON** (`--json` oder stdout ist kein TTY): genau ein JSON-Objekt auf stdout, Prompts und Fehlertexte auf stderr. Mindestfelder:

```json
{"befehl": "suche", "ok": true, "stelle": {"name": "Kreis Paderborn", "kennung": "PB"}, "anzahl": 99, "mindestens": false, "treffer": [{"kennzeichen": "PB-QA 700", "wert": "PB-QA700"}], "limit": 5}
```

```json
{"befehl": "frei", "ok": true, "frei": true, "kennzeichen": "PB-QA 700", "stelle": {"name": "Kreis Paderborn", "kennung": "PB"}}
```

```json
{"befehl": "watch", "ok": true, "stelle": {"name": "Kreis Paderborn", "kennung": "PB"}, "ausgangsstand": true, "anzahl": 0, "neu": []}
```

```json
{"befehl": "reservieren", "ok": true, "reservierungsnummer": "PB-2026-000123", "gueltig_bis": "13.03.2027", "pdf": null}
```

Bei Fehlern: `{"befehl": "...", "ok": false, "fehler": "...", "naechster_schritt": "..."}` und der passende Exit-Code. Auch Usage-Fehler mit `--json` liefern genau ein JSON-Objekt. Personendaten werden nie unmaskiert in JSON ausgegeben.

## Umgebungsvariablen

| Variable | Bedeutung |
|---|---|
| `WUNSCHKENNZEICHEN_BASE_URL` | Überschreibt die Basis-URL der gewählten Stelle (Fake-eKOL-Server). Die `LICENSEIDENTIFIER`-Query der Instanz bleibt erhalten. |
| `WUNSCHKENNZEICHEN_HEUTE` | Nur für deterministische Tests: `JJJJ-MM-TT`. Produktiv wird das heutige Datum verwendet. |
| `WKZ_VORNAME`, `WKZ_NACHNAME`, `WKZ_GEBURTSDATUM`, `WKZ_STRASSE`, `WKZ_HAUSNUMMER`, `WKZ_PLZ`, `WKZ_ORT` | Personendaten für Agenten und Tests; überschreiben die Login-Config. Nie im Repo oder in Logs. |

## Config- und Zustandspfade

| Pfad | Inhalt | Rechte |
|---|---|---|
| `~/.config/wunschkennzeichen-cli/person.json` | Personendaten aus `login` | Datei 0600, Ordner 0700 |
| `~/.config/wunschkennzeichen-cli/config.json` | Standardstelle | Datei 0600, Ordner 0700 |
| `~/.local/state/wunschkennzeichen-cli/` | Watch-Zustand je Stelle und Muster | Dateien 0600, Ordner 0700 |

`XDG_CONFIG_HOME`, `XDG_STATE_HOME` und `HOME` werden respektiert. Tests verwenden ein frisches HOME/XDG unter `scratch/tmp`.

## Instanzen

`data/instanzen.json` ist die mitgelieferte Liste. Felder: `name`, `orte`, `unterscheidungszeichen`, `base_url`, `licenseidentifier`, `status` (`ok`, `captcha`, `cloudflare`). `status: captcha` und `status: cloudflare` werden angezeigt, aber nie umgangen: Exit 1 mit Browser-URL. Neue Instanzen nur nach live geprüfter Erreichbarkeit aufnehmen.
