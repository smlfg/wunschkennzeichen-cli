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

`reservieren` zeigt vor dem Absenden Stelle, Kennzeichen, Gebühr und Anschrift und fragt `[j/N]`. Mit `N`, Enter oder Strg+D wird nichts gesendet; `--confirm` ist nur für Agenten ohne Terminal. Personendaten kommen aus `wunschkennzeichen login` (Config 0600) oder für Agenten aus `WKZ_VORNAME`, `WKZ_NACHNAME`, `WKZ_GEBURTSDATUM`, `WKZ_STRASSE`, `WKZ_HAUSNUMMER`, `WKZ_PLZ` und `WKZ_ORT`.

Für Tests und Entwicklung überschreibt `WUNSCHKENNZEICHEN_BASE_URL` die Basis-URL der gewählten Stelle durch einen Fake-eKOL-Server. `WUNSCHKENNZEICHEN_HEUTE=JJJJ-MM-TT` macht datumsabhängige Ausgaben deterministisch.

## Stellen, Suche und Muster

`wunschkennzeichen stellen [SUCHWORT]` listet die mitgelieferten Zulassungsstellen. `stellen`, `suche`, `frei`, `watch` und `reservieren` akzeptieren einen Ort, Kreis, ein Unterscheidungszeichen oder einen Teilstring; bei Mehrdeutigkeit folgt im Terminal eine nummerierte Auswahl.

Muster dürfen `?` und `*` enthalten, zum Beispiel `"PB QA 7??"` oder `"PB-QA7??"`. Zusätzliche Filter: `--art normal|elektro|saison|historisch|motorrad`, `--buchstaben gleich|auf|ab` (gleiche, aufsteigende, absteigende Buchstaben) und `--ziffern schnaps|auf|ab|symmetrisch|glatt|zwilling` (Schnapszahl, aufsteigend, absteigend, symmetrisch, glatte Zahl, Zwillinge). `--limit N` begrenzt die Ausgabe auf höchstens 100 Treffer.

`wunschkennzeichen watch STELLE MUSTER` merkt sich den Ausgangsstand unter `~/.local/state/wunschkennzeichen-cli` (Datei 0600, Ordner 0700) und meldet beim nächsten Aufruf nur neu frei gewordene Kennzeichen. Der erste Aufruf zeigt den Ausgangsstand. Für cron gedacht, höflich mit maximal einer Suche pro Aufruf und höchstens fünf Mustern.

## Reservieren und Daten

Eine Reservierung ist eine schreibende Aktion. Das Tool prüft zuerst die Verfügbarkeit, zeigt die Zusammenfassung und sendet erst nach `j` die Personendaten und die Bestätigung. Die Schritte nach der Personendaten-Seite sind im Fake-Server nachgebaut; gegen eine echte Zulassungsstelle wird nie automatisch abgesendet. `wunschkennzeichen login` speichert die Personendaten in `~/.config/wunschkennzeichen-cli/person.json` mit Rechten 0600; `login --zeigen` zeigt sie maskiert, `logout` löscht sie. `wunschkennzeichen config stelle Paderborn` setzt die Standardstelle.

## Entwicklung

Die Bedienbarkeit für Menschen ist als UX-Spec in [docs/UX.md](docs/UX.md) festgehalten. Vor jeder Codezeile muss `python3 tests/harness/ux_check.py . --spec-only` grün sein; nach dem Bau prüfen `python3 tests/harness/ux_check.py .` und `python3 tests/harness/ux_session.py .` alle Sitzungen und Formularschritte gegen den Fake-Server. `tests/harness/` wird unverändert übernommen und nie abgeschwächt.
