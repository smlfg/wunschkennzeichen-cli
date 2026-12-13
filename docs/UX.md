# UX-Spec: wunschkennzeichen

`wunschkennzeichen` prüft frei verfügbare Wunschkennzeichen bei Kfz-Zulassungsstellen, die die kommunale Software eKOL-WKZ (Telecomputer GmbH, Pfad `/wkz/`) einsetzen. Menschen wählen die Stelle per Ort, Kreis oder Unterscheidungszeichen, suchen eine konkrete Kombination oder ein Muster und können ein freies Kennzeichen reservieren. Alle Befehle sind so abtippbar, wie ein Mensch sie im Terminal eingibt.

Die Live-Erkundung vom 13.12.2026 nutzte nur lesende Anfragen. Die Suche und die Seite bis zu den Personendaten wurden live gesehen; das Absenden der Personendaten, die Zusammenfassung und die Bestätigung mit Reservierungsnummer sind synthetisch nachgebaut und in den Formsteps als solche markiert. Echte Reservierungen werden nie gegen eine echte Zulassungsstelle gesendet.

## Meta

Das Meta-Objekt benennt den Befehlsnamen im PATH, den Installationsbefehl und alle Umgebungsvariablen. `WUNSCHKENNZEICHEN_BASE_URL` ersetzt die Basis-URL der gewählten Stelle durch einen Fake-eKOL-Server; `WUNSCHKENNZEICHEN_HEUTE` dient nur deterministischen Tests. Die `credential_env`-Variablen sind die Personendaten für Agenten und Tests; im Terminal fragt `wunschkennzeichen login` dieselben Felder interaktiv ab und speichert sie mit Rechten 0600.

```ux-meta
{"tool": "wunschkennzeichen",
 "install": "pipx install git+https://github.com/smlfg/wunschkennzeichen-cli",
 "base_url_env": "WUNSCHKENNZEICHEN_BASE_URL",
 "env": {"WUNSCHKENNZEICHEN_HEUTE": "2026-12-13"},
 "credential_env": ["WKZ_VORNAME", "WKZ_NACHNAME", "WKZ_GEBURTSDATUM", "WKZ_STRASSE", "WKZ_HAUSNUMMER", "WKZ_PLZ", "WKZ_ORT"]}
```

## Sitzungen

### Installation und Login

Der Login fragt die Personendaten interaktiv ab, zeigt keine Geheimnisse an und speichert sie in `~/.config/wunschkennzeichen-cli/person.json` (Datei 0600, Ordner 0700). Die Beispieldaten sind Fantasiedaten und gehören keinem realen Menschen.

```ux-session
$ pipx install git+https://github.com/smlfg/wunschkennzeichen-cli
$ wunschkennzeichen login
< Vorname:
> Erika
< Nachname:
> Mustermann
< Geburtsdatum (TT.MM.JJJJ):
> 01.01.1970
< Straße:
> Musterweg
< Hausnummer:
> 1
< Postleitzahl:
> 12345
< Ort:
> Musterstadt
< Personendaten gespeichert: ~/.config/wunschkennzeichen-cli/person.json (0600)
! exit 0
```

### Zulassungsstelle per Ort finden

Die Stelle wird per menschlichem Namen, Ort oder Unterscheidungszeichen gewählt, nicht per URL oder `LICENSEIDENTIFIER`. Tippfehler werden toleriert; ein ähnlicher Fremdname darf nicht gewinnen.

```ux-session
$ wunschkennzeichen stellen pader
< Kreis Paderborn (PB, BÜR) – ekol.kreis-paderborn.de/wkz/
! exit 0
```

### Freie Kennzeichen nach Muster suchen

Der Suchbegriff steht positional. Die Ausgabe zeigt die Stelle, die Anzahl und die Kennzeichen in natürlicher Schreibweise. Die Trefferliste der Quelle ist bei 100 gedeckelt; dann meldet das Tool „mindestens 100 frei“ statt einer genauen Zahl.

```ux-session
$ wunschkennzeichen suche Paderborn "PB QA 7??" --limit 5
< Stelle: Kreis Paderborn (PB)
< 99 freie Kennzeichen (Kreis Paderborn, PB)
< 1) PB-QA 700
< 2) PB-QA 701
< 3) PB-QA 702
< 4) PB-QA 703
< 5) PB-QA 704
! exit 0
```

### Konkrete Kombination prüfen

`frei` prüft genau eine Kombination und antwortet mit „frei“ oder „nicht frei“ (Exit 0 bzw. 1). Fünf Ziffern oder verbotene Buchstabenkombinationen werden lokal abgefangen, bevor eine Anfrage an die Zulassungsstelle geht.

```ux-session
$ wunschkennzeichen frei Paderborn PB-QA700
< PB-QA 700 ist frei (Kreis Paderborn, PB)
! exit 0
```

### Kennzeichen reservieren

Die schreibende Aktion prüft zuerst die Verfügbarkeit, lädt die Personendaten aus der Login-Config und zeigt Stelle, Kennzeichen, Gebühr laut Seite und Anschrift. Danach fragt sie mit Default Nein. Erst nach `j` werden die Personendaten und die Reservierung bis zur endgültigen Bestätigung gesendet. `N`, Enter oder Strg+D senden nichts. Ohne TTY ist die Aktion nur mit `--confirm` möglich; ohne Login-Daten nennt der Fehler `wunschkennzeichen login`.

```ux-session
$ wunschkennzeichen reservieren Paderborn PB-QA700
< Stelle: Kreis Paderborn (PB)
< Kennzeichen: PB-QA 700
< Gebühr: 10,20 Euro zuzüglich 2,60 Euro Reservierung
< Person: Erika Mustermann, Musterweg 1, 12345 Musterstadt
< Reservierung verbindlich? [j/N]
> j
< Reservierung bestätigt
< Reservierungsnummer: PB-2026-000123
< Gültig bis: 13.03.2027
! exit 0
```

## Lesende Routen

Hier stehen alle lesenden Requests der Sitzungen gegen den Fake-Server. Der Ablauf ist stateful: Jede Antwort liefert ein Formular mit dynamischer `jsessionid`, frischen `PGUTSMSC`- und `TCSID`-Werten und der Aktion für den nächsten Schritt. Die Fixtures sind aus echten Paderborn-Antworten gekürzt; Tokens und Sitzungs-IDs sind durch stabile Platzhalter ersetzt. `result_99.html` ist die echte Antwort mit 99 Treffern.

```ux-routes
[{"method":"GET","path":"/","response":"tests/fixtures/ux/info.html","status":200,"content_type":"text/html; charset=utf-8"},
 {"method":"POST","path":"/controller;jsessionid=R1","response":"tests/fixtures/ux/tree.html","status":200,"content_type":"text/html; charset=utf-8"},
 {"method":"POST","path":"/controller;jsessionid=R2","response":"tests/fixtures/ux/tree_selected.html","status":200,"content_type":"text/html; charset=utf-8"},
 {"method":"POST","path":"/controller;jsessionid=R3","response":"tests/fixtures/ux/search.html","status":200,"content_type":"text/html; charset=utf-8"},
 {"method":"POST","path":"/controller;jsessionid=R4","response":"tests/fixtures/ux/result_99.html","status":200,"content_type":"text/html; charset=utf-8"}]
```

## Formularschritte der schreibenden Aktion

Die Liste enthält alle Requests nach der Trefferliste bis zur endgültigen Bestätigung. Das Öffnen der Personendaten-Seite (`treffer_waehlen`) löst noch keine Reservierung aus und läuft deshalb vor der `[j/N]`-Frage. Erst `personendaten_senden` und `reservierung_bestaetigen` folgen nach der Bestätigung. Die Personendaten-Seite wurde live bis zum Formular erkundet; das Absenden und die Bestätigung sind synthetisch.

```ux-formsteps
[{"id":"treffer_waehlen","method":"POST","path":"/controller;jsessionid=W1","sends":["PGUTSMSC","TCSID","WKZRESULTLIST_WKZ","ACTION_WKZLISTPAGE_NEXT"],"response":"tests/fixtures/ux/reservation_form.html","before_confirm":true,"live":"erkundet"},
 {"id":"personendaten_senden","method":"POST","path":"/controller;jsessionid=W2","sends":["PGUTSMSC","TCSID","USERDATA_SALUTATION","USERDATA_TITLE","USERDATA_FIRSTNAME","USERDATA_LASTNAME","USERDATA_LASTNAME2","USERDATA_BIRTHDATE","USERDATA_BIRTHPLACE","USERDATA_STREET","USERDATA_STREETNR","USERDATA_STREETNRCHAR","USERDATA_ZIPCODE","USERDATA_CITY","ACTION_USERDATA_NEXT"],"response":"tests/fixtures/ux/summary.html","live":"synthetisch"},
 {"id":"reservierung_bestaetigen","method":"POST","path":"/controller;jsessionid=W3","sends":["PGUTSMSC","TCSID","ACTION_SUMMARY_NEXT"],"response":"tests/fixtures/ux/confirmed.html","final":true,"live":"synthetisch"}]
```

Der letzte Schritt trägt `"final": true`. Fehlt ein Schritt oder endet die Aktion nach dem ersten Request, meldet `ux_check.py` UX08 und `ux_session.py` bricht den Lauf ab. Beide Gates müssen grün sein, bevor der Build als fertig gilt.
