# Anforderungen: wunschkennzeichen

## Zweck

`wunschkennzeichen` prüft frei verfügbare Wunschkennzeichen bei Kfz-Zulassungsstellen, die die kommunale Software eKOL-WKZ (Telecomputer GmbH, Pfad `/wkz/`) einsetzen, und kann ein freies Kennzeichen reservieren. Menschen und Agenten stellen damit die Alltagsfrage „Ist PB-SF 2026 frei, und wenn ja, reservier es mir?“ ohne die Zulassungsstellen-Weboberfläche einzeln aufrufen zu müssen.

Das Werkzeug ist ein eigenständiges CLI mit dem Befehlsnamen `wunschkennzeichen`. Es ist instanzübergreifend: eine mitgelieferte Liste bekannter Stellen wird per Ort, Kreis oder Unterscheidungszeichen ausgewählt, nicht per URL oder `LICENSEIDENTIFIER`.

## Nutzer-Aufgaben

1. **Zulassungsstelle finden.** Eine Stelle per menschlichem Namen, Ort oder Unterscheidungszeichen auswählen („Paderborn“, „Büren“, „PB“, „Aachen“), tippfehlertolerant. Bei Mehrdeutigkeit im Terminal eine nummerierte Auswahl, ohne Terminal eine Liste und Exit 2.
2. **Freie Kennzeichen nach Muster suchen.** Kombination oder Muster angeben („PB QA 7??“, „AB 1*“), optional Sonderwünsche (Schnapszahl, Zwillinge, auf-/absteigend, gleiche Buchstaben), Ergebnis als lesbare Liste mit Anzahl und natürlicher Schreibweise.
3. **Konkrete Kombination prüfen.** Eine exakte Kombination prüfen und mit „frei“ oder „nicht frei“ antworten (Exit 0 bzw. 1).
4. **Watch.** Ein Muster beobachten und beim nächsten Aufruf nur neu frei gewordene Kennzeichen melden; erster Aufruf ist der Ausgangsstand. Für cron geeignet, maximal eine Suche pro Aufruf und höchstens fünf Muster.
5. **Personendaten hinterlegen.** Personendaten einmal interaktiv über `login` in einer Config mit Rechten 0600 speichern, maskiert anzeigen (`login --zeigen`) und löschen (`logout`). Agenten nutzen die `credential_env`-Variablen.
6. **Reservieren.** Ein freies Kennzeichen prüfen, Personendaten aus Config oder Terminal übernehmen, Stelle/Kennzeichen/Gebühr/Anschrift zusammenfassen und erst nach ausdrücklichem `j` die Reservierung bis zur endgültigen Bestätigung senden. Ohne Terminal nur mit `--confirm`.
7. **Standardstelle setzen.** Eine Stelle dauerhaft als Standard konfigurieren (`config stelle Paderborn`).

## Nachfrage

Quelle: Demand-Gate vom 13.12.2026, Belege unter `scratch/ref/wkz-live/demand.md` (Tool-Brief).

- PyPI `wunschkennzeichen`, `wunschkennzeichen-cli` und `wkz`: 404, kein Paket.
- npm `wunschkennzeichen`: 0 Treffer.
- GitHub-Suche `wunschkennzeichen mcp`, `wunschkennzeichen cli`, `ekol wkz`: 0 Repositories.
- MCP-Registry: 0 Einträge; Glama: 0 Einträge.
- GitHub-Suche `wunschkennzeichen`: 7 Eigenbau-Wächter, alle mit 0 Sternen; drei davon aktiv 10–12/2026:
  - `Pascal787/kennzeichen` (Stuttgart, Push 13.12.2026)
  - `zekrom-cmd/kennzeichen-waechter` (Solingen über `kfz-egov.regioit.de/wkz`, Push 11.12.2026)
  - `Sway404/KennzeichenCheck` (Braunschweig/Peine über `wkz.landkreis-peine.de/wkz`, 01/2026)
  - außerdem `betimgithub/wunschkennzeichen` (10/2026), `plexx-dev/wkz-rs` (2024), `jatty/wkz` (2024), `karacaltan/wunschkennzeichenpruefen` (2021).

Lücke: Es gibt kein installierbares, instanzübergreifendes Werkzeug und keinen MCP-Server. Die vorhandenen Projekte sind einzelne, nicht installierbare Wächter für je eine Stelle.

## Datenquelle

- Stateful HTML-Formularablauf der kommunalen Software eKOL-WKZ unter `<base_url>/wkz/` mit `JSESSIONID`-Cookie und den bei jedem Schritt frisch zu übernehmenden Hidden-Feldern `PGUTSMSC` und `TCSID`.
- Ablauf: Info-Seite → Kennzeichenart-Baum (Unterscheidungszeichen, Arten) → Suchformular (`WKZSEARCH_CHARS`, `WKZSEARCH_NUMS`, Sonderwünsche) → Ergebnisliste (`WKZRESULTLIST_WKZ`) → Personendaten → Zusammenfassung → Bestätigung.
- Live erkundete Instanzen ohne Captcha (13.12.2026): Kreis Paderborn (`PB`, `BÜR`), StädteRegion Aachen (`AC`, `MON`), Kreis Düren (`DN`), Kreis Coesfeld (`COE`, `LH`), Landkreis Peine (`PE`; Formular erreichbar, Suche am 13.12. mit Backend-Fehler).
- Nur erkennbar, nicht unterstützt: Leipzig und Dresden (Captcha), Wuppertal (Cloudflare 403). Captchas werden nie umgangen; das Tool nennt die Browser-URL und endet mit Fehler.
- Instanzliste in `data/instanzen.json` mit `name`, `orte`, `unterscheidungszeichen`, `base_url`, `licenseidentifier`, `status` (`ok`, `captcha`, `cloudflare`). Weitere Instanzen nur nach live geprüfter Erreichbarkeit.

## Grenzen

- **Inoffiziell.** Das Tool nutzt die öffentliche HTML-Oberfläche der Zulassungsstellen, keine offizielle API. Änderungen an eKOL können das Werkzeug brechen; Fehler nennen den nächsten Schritt statt einer Garantie.
- **Live nur lesend getestet.** Suche, konkrete Prüfung und die Seite bis zum Personendatenformular wurden live gesehen. Das Absenden der Personendaten, die Zusammenfassung und die Bestätigung mit Reservierungsnummer sind synthetisch nachgebaut und im Fake-Server getestet. Gegen eine echte Zulassungsstelle wird nie automatisch reserviert.
- **Keine Captcha-Umgehung, kein Massen-Scan.** Bei Captcha oder Cloudflare endet das Tool mit Browser-URL. Live höchstens eine Anfrage pro Sekunde, `--limit` höchstens 100, Watch höchstens fünf Muster.
- **Datenschutz.** Personendaten nur über `login` (Config 0600) oder Terminal-Prompt; `credential_env` nur für Agenten und Tests. Keine Personendaten in Repo, Logs, Fehlermeldungen, Cache oder Scratch-Protokollen. Debug-Ausgaben maskieren `USERDATA_*`.
- **Instanzabhängigkeit.** Erlaubte Kennzeichenlängen und verbotene Buchstabenkombinationen stehen im Hinweistext der jeweiligen Instanz. Das Tool prüft lokal vor und zeigt die Regel der Instanz; es gibt keine bundesweit einheitliche Annahme.
- **Deckel bei 100.** Die Quelle liefert höchstens 100 Treffer pro Suche. Bei 100 Treffern meldet das Tool „mindestens 100 frei – Muster verfeinern“, nie „genau 100“.
