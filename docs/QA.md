# Pflicht-QA

- Datum: 2026-12-14
- Tool: `wunschkennzeichen` 0.1.0, Commit `e335e72`
- Installation: `pipx install git+https://github.com/smlfg/wunschkennzeichen-cli` nach `./scratch/pipx`, Aufruf ausschließlich über `PATH=$PWD/scratch/pipx/bin:$PATH` (Protokoll `scratch/qa/pipx-install.log`; installierte `cli.py`/`client.py` sind identisch mit dem Repo-Stand).
- Prüfer: separater QA-Lauf, nicht der Entwickler. Live nur lesende Anfragen; die schreibende Reservierung lief ausschließlich gegen den Fake-Server (`tests/harness/fake_server.py` mit den ux-routes).
- `tests/harness/` blieb unverändert.

## Ergebnis

**51 von 51 Prüfungen OK.** Die vier anfangs belegten FAILs (#33–#36) sind in S6 behoben und live nachgeprüft.

| # | Prüfung | Befehl | Erwartet | Ergebnis | Beleg (gekürzt) |
|---|---|---|---|---|---|
| 1 | Frische Installation | `pipx install git+https://…` (Protokoll) | Installation erfolgreich, `wunschkennzeichen` im PATH | OK | `installed package wunschkennzeichen-cli 0.1.0` |
| 2 | Version/Help | `wunschkennzeichen --version`; `--help`; ohne Argumente | je Exit 0, verständlich | OK | `wunschkennzeichen 0.1.0`; Usage mit 8 Befehlen; Exit 0 |
| 3 | Testsuite | `scratch/venv/bin/pytest -q` | grün | OK | `97 passed in 70.76s` (nach Fixes) |
| 4 | UX-Gate statisch | `python3 tests/harness/ux_check.py .` | PASS | OK | UX00–UX09 alle PASS |
| 5 | UX-Gate Sitzungen | `python3 tests/harness/ux_session.py .` | PASS | OK | alle 5 Sitzungen, Lauf a/b PASS |
| 6 | Schnellstart Stelle | `wunschkennzeichen stellen pader` (PTY) | Kreis Paderborn | OK | `Kreis Paderborn (PB, BÜR) – …` |
| 7 | Schnellstart Suche | `wunschkennzeichen suche Paderborn "PB QA 7??" --limit 5` (PTY, live) | 99 Treffer, lesbare Liste | OK | `99 freie Kennzeichen …`; `1) PB-QA 700` … `5) PB-QA 704` |
| 8 | Schnellstart frei | `wunschkennzeichen frei Paderborn PB-QA700` (live) | frei, Exit 0 | OK | `PB-QA 700 ist frei (Kreis Paderborn, PB)` |
| 9 | Schnellstart login | `wunschkennzeichen login` (PTY, Fantasiedaten) | speichert 0600/0700 | OK | `Personendaten gespeichert: … (0600)`; Ordner `700`, Datei `600` |
| 10 | Schnellstart reservieren N | `wunschkennzeichen reservieren Paderborn PB-QA700` + `N` (Fake) | nichts senden, Exit 0 | OK | `Reservierung verbindlich? [j/N] Nicht reserviert.` |
| 11 | Schnellstart reservieren j | wie #10, aber `j` (Fake) | Bestätigung mit Nummer | OK | `Reservierungsnummer: PB-2026-000123`, `Gültig bis: 13.03.2027` |
| 12 | Tippfehler | `wunschkennzeichen stellen paderbornn` | Paderborn | OK | `Kreis Paderborn (PB, BÜR)` |
| 13 | Ort ohne Umlaut | `wunschkennzeichen stellen bueren` | Paderborn/Büren | OK | `Kreis Paderborn (PB, BÜR)` |
| 14 | Umlaut | `wunschkennzeichen stellen "Büren"` | Paderborn/Büren, Umlaut korrekt | OK | `Kreis Paderborn (PB, BÜR)` |
| 15 | Ähnlicher Fremdname | `wunschkennzeichen stellen peine` | Landkreis Peine, nicht Paderborn | OK | `Landkreis Peine (PE)` |
| 16 | Unbekannte Stelle | `wunschkennzeichen stellen "München"` | Exit 2 mit Vorschlägen | OK | `nicht gefunden`; `ähnlich: … Kreis Paderborn.` |
| 17 | Mehrdeutig mit TTY | `wunschkennzeichen frei kreis PB-QA700` + `3` | nummerierte Auswahl | OK | `Stelle wählen [1-4]:` → `PB-QA 700 ist frei` |
| 18 | Mehrdeutig ohne TTY | gleiche Stelle, Pipe | Exit 2, Liste | OK | `"kreis" ist mehrdeutig: …`; Exit 2 |
| 19 | Trefferformat/Zählzeile | `suche Paderborn "PB QA 7??" --limit 5` | Stelle, Anzahl, `PB-QA 700` | OK | `Stelle: Kreis Paderborn (PB)`; `99 freie Kennzeichen (Kreis Paderborn, PB)` |
| 20 | Deckel bei 100 | `suche Paderborn "PB-A? 1??" --limit 5` | „mindestens 100“, nie „genau 100“ | OK | `mindestens 100 frei – Muster verfeinern (Kreis Paderborn, PB)` |
| 21 | Leere Treffer (belegt) | `suche Paderborn "PB-A 123"` | 0 freie, Exit 0 | OK | `0 freie Kennzeichen (Kreis Paderborn, PB)`; Exit 0 |
| 22 | Konkret belegt | `frei Paderborn PB-A123`; `frei … PB-XY4711` | „nicht frei“, Exit 1 | OK | `PB-A 123 ist nicht frei …`; Exit 1 |
| 23 | Filter Buchstaben gleich | `suche Paderborn "PB *" --buchstaben gleich --limit 100` | jeder Treffer mit gleichen Buchstaben | OK | 100 Treffer, 0 Verletzungen (z. B. `PB-AA …`) |
| 24 | Filter Buchstaben auf | `… --buchstaben auf …` | jeder Treffer aufsteigend | OK | 100 Treffer, 0 Verletzungen |
| 25 | Filter Buchstaben ab | `suche Paderborn "PB-B? 1??" --buchstaben ab --limit 100` | jeder Treffer absteigend | OK | 45 Treffer, 0 Verletzungen (`PB-BA …`) |
| 26 | Filter Ziffern Schnapszahl | `suche Paderborn "PB *" --ziffern schnaps --limit 100` | jede Ziffernfolge gleiche Ziffern | OK | 100 Treffer, 0 Verletzungen |
| 27 | Filter Ziffern aufsteigend | `… --ziffern auf …` | jede Ziffernfolge aufsteigend | OK | 62 Treffer, 0 Verletzungen |
| 28 | Filter Ziffern absteigend | `… --ziffern ab …` | jede Ziffernfolge absteigend | OK | 90 Treffer, 0 Verletzungen |
| 29 | Filter symmetrisch | `… --ziffern symmetrisch …` | jede Ziffernfolge Palindrom | OK | 100 Treffer, 0 Verletzungen |
| 30 | Filter glatte Zahl | `… --ziffern glatt …` | jede Ziffernfolge endet auf 0 | OK | 100 Treffer, 0 Verletzungen |
| 31 | Filter Zwillinge | `… --ziffern zwilling …` | jede Ziffernfolge wiederholt sich | OK | 100 Treffer, 0 Verletzungen |
| 32 | Live-Instanz Paderborn | Suche/frei live | Daten der richtigen Stelle | OK | `Kreis Paderborn (PB)`, plausible Treffer |
| 33 | Live-Instanz Aachen | `suche Aachen "AC AA 1*" --limit 3` | Treffer | OK (nach Fix 05bd0c0) | live: `mindestens 100 frei …`; `AC-AA 1003` (`scratch/qa/200-live-aachen-after.json`) |
| 34 | Live-Instanz Düren | `suche Düren "DN AA 1*" --limit 3` | Treffer | OK (nach Fix 05bd0c0) | live: Exit 0, `Kreis Düren (DN)`, 0 freie (`scratch/qa/201-live-dueren-after.json`) |
| 35 | Live-Instanz Coesfeld | `suche Coesfeld "COE AA 1*" --limit 3` | Treffer | OK (nach Fix 05bd0c0) | live: Exit 0, `Kreis Coesfeld (COE)`, 0 freie (`scratch/qa/202-live-coesfeld-after.json`) |
| 36 | Live-Instanz Peine | `suche Peine "PE AA 1*" --limit 3` | Treffer | OK (nach Fix e3865d4) | live: `mindestens 100 frei …`; `PE-AA 101` (`scratch/qa/203-live-peine-after.json`) |
| 37 | Aachen mit Basis-Override | `WUNSCHKENNZEICHEN_BASE_URL=https://kfz-egov.regioit.de/wkz/ suche Aachen …` | Treffer | OK | `mindestens 100 frei …`; `AC-AA 1003` |
| 38 | Düren/Coesfeld mit Override | analog mit jeweiliger Basis-URL | plausible Antwort | OK | `Kreis Düren (DN)` bzw. `Kreis Coesfeld (COE)`, Exit 0 |
| 39 | Captcha Leipzig/Dresden | `suche Leipzig …`; `suche Dresden …` | Exit 1, Browser-URL, keine Umgehung | OK | `Sicherheitsabfrage`; `Im Browser öffnen: https://…` |
| 40 | Cloudflare Wuppertal | `suche Wuppertal …` | Exit 1, Browser-URL | OK | `durch Cloudflare geschützt`; Browser-Link |
| 41 | Login EOF/Teileingabe | `login` mit `</dev/null`; nur `Erika` | Exit 2, kein Traceback | OK | `Login abgebrochen: Eingabe fehlt.` + nächster Schritt |
| 42 | Login maskiert | `login --zeigen` | nur maskierte Daten | OK | `Vorname: E****`, `Geburtsdatum: 01.01.****` |
| 43 | Logout | `logout` | idempotent löschen | OK | `Personendaten gelöscht.`; `person.json` weg |
| 44 | Config | `config stelle Paderborn`; `config zeigen` | Standardstelle, 0600 | OK | `Standardstelle gespeichert …`; `config.json` `600` |
| 45 | Watch | `watch Paderborn "PB QA 7??"` zweimal (Fake) | erster Lauf Ausgangsstand, zweiter keine neuen | OK | `Ausgangsstand: 99 …`; `keine neuen freien Kennzeichen`; Ordner `700`, Datei `600` |
| 46 | Reservieren ohne TTY | `reservieren …` (Pipe, ohne `--confirm`) | Exit 2 mit nächstem Schritt | OK | `Ohne Terminal ist für reservieren --confirm nötig.` |
| 47 | Agenten-Reservierung | `reservieren … --confirm --json` mit `WKZ_*` (Fake) | JSON mit Nummer | OK | `{"ok": true, "reservierungsnummer": "PB-2026-000123", …}` |
| 48 | Netzfehler | `WUNSCHKENNZEICHEN_BASE_URL=http://127.0.0.1:1/ frei …` | Exit 3, nächster Schritt, kein Traceback | OK | `Keine Verbindung … ConnectionError.`; `Nächster Schritt: Internetverbindung prüfen …` |
| 49 | Ungültige Basis-URL | `WUNSCHKENNZEICHEN_BASE_URL=not-a-url frei …` | Exit 2, klare Meldung | OK | `… ist keine gültige URL: 'not-a-url'.` |
| 50 | JSON-Modus | `--json` vor/nach dem Unterkommando, Pipe | genau ein valides JSON-Objekt | OK | alle geprüften Ausgaben mit `json.load` lesbar |
| 51 | Lokale Vorprüfung | `suche … "PB QA 12345"`; `frei … PB-SS123` | Exit 2 ohne Quellanfrage | OK | `Zu viele Ziffern …`; `Buchstabenkombination SS ist nicht erlaubt.` |

## Behobene FAILs (Nachprüfung S6)

1. **Aachen, Düren, Coesfeld (ehemals #33–#35)** sind mit Commit `05bd0c0` behoben: `build_base_url()` hängt den `licenseidentifier` auch ohne `WUNSCHKENNZEICHEN_BASE_URL` an die Basis-URL an. Live nachgeprüft mit `suche Aachen "AC AA 1*" --limit 3` (`AC-AA 1003`), `suche Düren "DN AA 1*" --limit 3` (Exit 0) und `suche Coesfeld "COE AA 1*" --limit 3` (Exit 0); Protokolle `scratch/qa/200-live-aachen-after.json`, `201-live-dueren-after.json`, `202-live-coesfeld-after.json`.
2. **Peine (ehemals #36)** ist mit Commit `e3865d4` behoben: Bei urlencodierten Bytes setzt der Client jetzt `Content-Type: application/x-www-form-urlencoded; charset=<Instanz-Charset>`. Live nachgeprüft mit `suche Peine "PE AA 1*" --limit 3` (`mindestens 100 frei`, `PE-AA 101`, Exit 0); Protokoll `scratch/qa/203-live-peine-after.json`.

Ursprungsbelege: `scratch/qa/97-debug-aachen.log`, `scratch/qa/98-debug-peine.log`, `scratch/qa/99-peine-ct.log`.

## Hinweise ohne FAIL

- `--buchstaben ab` mit sehr breitem Muster (`PB *`) ergibt 0 Treffer, weil die Quelle unter „Absteigend“ bei Wildcard-Mustern aufsteigende Paare (z. B. `AZ`) liefert und der clientseitige Filter sie korrekt verwirft. Mit eingegrenztem Muster (`PB-B? 1??`) kommen 45 echte absteigende Treffer (`PB-BA …`). Kein Fehlverhalten des Filters, aber eine Eigenheit der Quelle.
- Die Live-Prüfung sandte höchstens eine Anfrage pro Sekunde und rief keine schreibenden Schritte gegen echte Stellen auf.
