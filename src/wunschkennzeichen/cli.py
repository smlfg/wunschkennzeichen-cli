"""Kommandozeile für wunschkennzeichen."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys

from . import __version__
from .client import BASE_URL_ENV, EkzClient
from .config import (
    delete_file,
    load_config,
    load_person,
    load_watch_state,
    mask_person,
    person_path,
    require_person,
    save_config,
    save_person,
    save_watch_state,
    validate_person,
    watch_key,
)
from .errors import InputError, NotFoundError, UsageError, WkzError
from .instances import (
    Instance,
    default_instance,
    format_instance_line,
    load_instances,
    search_instances,
    suggestions,
)
from .patterns import parse_pattern, value_display

COMMANDS = ("stellen", "suche", "frei", "watch", "login", "logout", "reservieren", "config")
ART_CHOICES = ("normal", "elektro", "saison", "historisch", "motorrad")
BUCHSTABEN_CHOICES = ("gleich", "auf", "ab")
ZIFFERN_CHOICES = ("schnaps", "auf", "ab", "symmetrisch", "glatt", "zwilling")
PERSON_FIELDS = (
    ("firstname", "Vorname"),
    ("lastname", "Nachname"),
    ("birthdate", "Geburtsdatum (TT.MM.JJJJ)"),
    ("street", "Straße"),
    ("streetnr", "Hausnummer"),
    ("zipcode", "Postleitzahl"),
    ("city", "Ort"),
)


class Emitter:
    def __init__(self, command: str, json_mode: bool):
        self.command = command
        self.json_mode = json_mode

    def text(self, line: str = "") -> None:
        if not self.json_mode:
            print(line)

    def data(self, payload: dict) -> None:
        if self.json_mode:
            body = {"befehl": self.command, "ok": True, **payload}
            print(json.dumps(body, ensure_ascii=False))

    def ask(self, prompt: str) -> str:
        if self.json_mode:
            print(prompt, end="", file=sys.stderr, flush=True)
        else:
            print(prompt, end="", flush=True)
        try:
            return sys.stdin.readline()
        except (EOFError, KeyboardInterrupt):
            return ""


def _translate_usage(message: str) -> str:
    match = re.fullmatch(r"the following arguments are required: (.+)", message)
    if match:
        return f"Es fehlen Pflichtangaben: {match.group(1)}."
    match = re.fullmatch(r"unrecognized arguments: (.+)", message)
    if match:
        return f"Unbekannte Argumente: {match.group(1)}."
    match = re.fullmatch(
        r"argument (--?[^:]+): invalid choice: (.*?) \(choose from (.*)\)", message
    )
    if match:
        return (
            f"Ungültiger Wert für {match.group(1)}: {match.group(2)}. "
            f"Erlaubt: {match.group(3)}."
        )
    match = re.fullmatch(r"argument (--?[^:]+): invalid int value: (.+)", message)
    if match:
        return f"Ungültige Zahl für {match.group(1)}: {match.group(2)}."
    match = re.fullmatch(r"argument (--?[^:]+): expected one argument", message)
    if match:
        return f"Für {match.group(1)} fehlt ein Wert."
    return message


class Parser(argparse.ArgumentParser):
    def error(self, message: str) -> None:  # type: ignore[override]
        raise UsageError(
            _translate_usage(message),
            "Nächster Schritt: wunschkennzeichen --help",
        )


def _add_json(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--json",
        action="store_true",
        default=argparse.SUPPRESS,
        help="Maschinenlesbares JSON-Objekt ausgeben",
    )


def build_parser() -> argparse.ArgumentParser:
    parser = Parser(
        prog="wunschkennzeichen",
        description=(
            "Freie Wunschkennzeichen bei eKOL-Zulassungsstellen suchen, "
            "beobachten und reservieren."
        ),
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    _add_json(parser)
    sub = parser.add_subparsers(dest="befehl", metavar="BEFEHL", required=False)

    stellen = sub.add_parser("stellen", help="Zulassungsstellen anzeigen")
    _add_json(stellen)
    stellen.add_argument("suchwort", nargs="?", help="Ort, Kreis, Name oder Unterscheidungszeichen")
    stellen.set_defaults(func=cmd_stellen)

    suche = sub.add_parser("suche", help="Freie Kennzeichen nach Muster suchen")
    _add_json(suche)
    suche.add_argument("stelle", help="Ort, Kreis, Name oder Unterscheidungszeichen")
    suche.add_argument("muster", help='Muster wie "PB QA 7??" oder "AB 1*"')
    suche.add_argument("--art", choices=ART_CHOICES, default="normal", help="Kennzeichenart")
    suche.add_argument("--buchstaben", choices=BUCHSTABEN_CHOICES, help="Buchstabenfilter")
    suche.add_argument("--ziffern", choices=ZIFFERN_CHOICES, help="Ziffernfilter")
    suche.add_argument("--limit", type=int, default=20, help="Höchstens N Treffer (1–100)")
    suche.set_defaults(func=cmd_suche)

    frei = sub.add_parser("frei", help="Genau eine Kombination prüfen")
    _add_json(frei)
    frei.add_argument("stelle", help="Ort, Kreis, Name oder Unterscheidungszeichen")
    frei.add_argument("kennzeichen", help="Zum Beispiel PB-QA700")
    frei.set_defaults(func=cmd_frei)

    watch = sub.add_parser("watch", help="Ein Muster beobachten")
    _add_json(watch)
    watch.add_argument("stelle", help="Ort, Kreis, Name oder Unterscheidungszeichen")
    watch.add_argument("muster", help='Muster wie "PB QA 7??" oder "AB 1*"')
    watch.add_argument("--art", choices=ART_CHOICES, default="normal", help="Kennzeichenart")
    watch.add_argument("--buchstaben", choices=BUCHSTABEN_CHOICES, help="Buchstabenfilter")
    watch.add_argument("--ziffern", choices=ZIFFERN_CHOICES, help="Ziffernfilter")
    watch.set_defaults(func=cmd_watch)

    login = sub.add_parser("login", help="Personendaten interaktiv speichern")
    _add_json(login)
    login.add_argument("--zeigen", action="store_true", help="Gespeicherte Daten maskiert anzeigen")
    login.set_defaults(func=cmd_login)

    logout = sub.add_parser("logout", help="Personendaten löschen")
    _add_json(logout)
    logout.set_defaults(func=cmd_logout)

    reservieren = sub.add_parser("reservieren", help="Freies Kennzeichen reservieren")
    _add_json(reservieren)
    reservieren.add_argument("stelle", help="Ort, Kreis, Name oder Unterscheidungszeichen")
    reservieren.add_argument("kennzeichen", help="Zum Beispiel PB-QA700")
    reservieren.add_argument("--confirm", action="store_true", help="Ohne Rückfrage bestätigen")
    reservieren.add_argument("--pdf", metavar="DATEI", help="Reservierungsbestätigung als PDF speichern")
    reservieren.set_defaults(func=cmd_reservieren)

    config = sub.add_parser("config", help="Standardstelle verwalten")
    _add_json(config)
    config_sub = config.add_subparsers(dest="config_befehl", metavar="AKTION", required=True)
    config_stelle = config_sub.add_parser("stelle", help="Standardstelle setzen")
    _add_json(config_stelle)
    config_stelle.add_argument("stelle", help="Ort, Kreis, Name oder Unterscheidungszeichen")
    config_stelle.set_defaults(func=cmd_config_stelle)
    config_zeigen = config_sub.add_parser("zeigen", help="Konfiguration anzeigen")
    _add_json(config_zeigen)
    config_zeigen.set_defaults(func=cmd_config_zeigen)
    return parser


def _command_from_argv(argv: list[str]) -> str:
    for token in argv:
        if token in COMMANDS:
            return token
    return "wunschkennzeichen"


def _json_mode(args: argparse.Namespace, argv: list[str]) -> bool:
    return bool(getattr(args, "json", False)) or "--json" in argv or not sys.stdout.isatty()


def _interactive(json_mode: bool) -> bool:
    return not json_mode and sys.stdin.isatty() and sys.stdout.isatty()


def _payload(instance: Instance, kennung: str | None = None) -> dict:
    return {
        "name": instance.name,
        "kennung": kennung or instance.kennung,
        "kennungen": list(instance.unterscheidungszeichen),
        "host": instance.host_path,
    }


def _resolve_stelle(query: str | None, json_mode: bool) -> Instance:
    instances = load_instances()
    if not query or not query.strip():
        name = load_config().get("stelle")
        for instance in instances:
            if name and instance.name == name:
                return instance
        return default_instance(instances)
    matches = search_instances(query, instances)
    if not matches:
        raise InputError(
            f'Zulassungsstelle "{query}" nicht gefunden.',
            "Nächster Schritt: `wunschkennzeichen stellen` zeigt alle Stellen; "
            f"ähnlich: {', '.join(suggestions(query, instances))}.",
        )
    if len(matches) == 1:
        return matches[0]
    if _interactive(json_mode):
        print("Mehrere Zulassungsstellen passen:")
        for index, instance in enumerate(matches, start=1):
            print(f"{index}) {format_instance_line(instance)}")
        answer = _ask_text(f"Stelle wählen [1-{len(matches)}]: ") or ""
        try:
            chosen = int(answer.strip())
        except ValueError:
            chosen = 0
        if 1 <= chosen <= len(matches):
            return matches[chosen - 1]
    raise InputError(
        f'Zulassungsstelle "{query}" ist mehrdeutig: '
        + ", ".join(instance.name for instance in matches[:8])
        + ".",
        "Nächster Schritt: genaueren Ort, Kreis oder ein Unterscheidungszeichen angeben.",
    )


def _ask_text(prompt: str) -> str:
    print(prompt, end="", flush=True)
    try:
        return sys.stdin.readline()
    except (EOFError, KeyboardInterrupt):
        return ""


def _client(instance: Instance) -> EkzClient:
    return EkzClient(instance, base_override=os.environ.get(BASE_URL_ENV))


def _print_stelle(emitter: Emitter, instance: Instance, kennung: str) -> None:
    emitter.text(f"Stelle: {instance.name} ({kennung})")


def _check_limit(limit: int) -> None:
    if not 1 <= limit <= 100:
        raise InputError(
            "--limit muss zwischen 1 und 100 liegen.",
            "Nächster Schritt: --limit 20 verwenden.",
        )


def _search_lines(
    emitter: Emitter, instance: Instance, pattern, hits: list[str], total: int, capped: bool
) -> None:
    _print_stelle(emitter, instance, pattern.kennung)
    kennung = pattern.kennung
    if capped:
        emitter.text(f"mindestens 100 frei – Muster verfeinern ({instance.name}, {kennung})")
    else:
        emitter.text(f"{total} freie Kennzeichen ({instance.name}, {kennung})")
    for index, value in enumerate(hits, start=1):
        emitter.text(f"{index}) {value_display(value, kennung)}")


def cmd_stellen(args: argparse.Namespace, emitter: Emitter) -> int:
    instances = load_instances()
    if getattr(args, "suchwort", None):
        matches = search_instances(args.suchwort, instances)
        if not matches:
            raise InputError(
                f'Zulassungsstelle "{args.suchwort}" nicht gefunden.',
                "Nächster Schritt: `wunschkennzeichen stellen` zeigt alle Stellen; "
                f"ähnlich: {', '.join(suggestions(args.suchwort, instances))}.",
            )
    else:
        matches = instances
    for instance in matches:
        emitter.text(format_instance_line(instance))
    emitter.data({"stellen": [instance.to_dict() for instance in matches]})
    return 0


def cmd_suche(args: argparse.Namespace, emitter: Emitter) -> int:
    _check_limit(args.limit)
    instance = _resolve_stelle(args.stelle, emitter.json_mode)
    pattern = parse_pattern(
        args.muster, instance.unterscheidungszeichen, instance.kennung, instance.regel
    )
    outcome = _client(instance).search(
        pattern,
        art=args.art,
        buchstaben=args.buchstaben,
        ziffern=args.ziffern,
        limit=args.limit,
    )
    total = len(outcome.hits)
    hits = outcome.hits[: args.limit]
    _search_lines(emitter, instance, pattern, hits, total, outcome.capped)
    emitter.data(
        {
            "stelle": _payload(instance, pattern.kennung),
            "anzahl": total,
            "mindestens": outcome.capped,
            "treffer": [
                {"kennzeichen": value_display(value, pattern.kennung), "wert": value}
                for value in hits
            ],
            "limit": args.limit,
        }
    )
    return 0


def cmd_frei(args: argparse.Namespace, emitter: Emitter) -> int:
    instance = _resolve_stelle(args.stelle, emitter.json_mode)
    pattern = parse_pattern(
        args.kennzeichen, instance.unterscheidungszeichen, instance.kennung, instance.regel
    )
    if not pattern.is_exact:
        raise InputError(
            "frei braucht eine genaue Kombination ohne ? oder *.",
            'Nächster Schritt: zum Beispiel "PB-QA700" angeben.',
        )
    value, _page = _client(instance).find_exact(pattern)
    display = value_display(pattern.normalized, pattern.kennung)
    frei = value is not None
    if frei:
        emitter.text(f"{display} ist frei ({instance.name}, {pattern.kennung})")
    else:
        emitter.text(f"{display} ist nicht frei ({instance.name}, {pattern.kennung})")
    emitter.data(
        {
            "frei": frei,
            "kennzeichen": display,
            "wert": value or pattern.normalized,
            "stelle": _payload(instance, pattern.kennung),
        }
    )
    return 0 if frei else 1


def cmd_watch(args: argparse.Namespace, emitter: Emitter) -> int:
    instance = _resolve_stelle(args.stelle, emitter.json_mode)
    pattern = parse_pattern(
        args.muster, instance.unterscheidungszeichen, instance.kennung, instance.regel
    )
    outcome = _client(instance).search(
        pattern,
        art=args.art,
        buchstaben=args.buchstaben,
        ziffern=args.ziffern,
        limit=100,
    )
    current = {value: value for value in outcome.hits[:100]}
    key = watch_key(
        instance.name,
        f"{pattern.normalized}|{args.art}|{args.buchstaben or ''}|{args.ziffern or ''}",
    )
    state = load_watch_state()
    baseline = key not in state
    if baseline and len(state) >= 5:
        raise InputError(
            "Es werden höchstens fünf Muster beobachtet.",
            "Nächster Schritt: mit `wunschkennzeichen watch` bestehende Muster "
            "weiter beobachten oder den Zustand unter ~/.local/state/"
            "wunschkennzeichen-cli/ löschen.",
        )
    previous = set(state.get(key) or [])
    if baseline:
        neu = []
        anzahl = len(current)
        emitter.text(f"Ausgangsstand: {anzahl} freie Kennzeichen ({instance.name}, {pattern.kennung})")
        for index, value in enumerate(current, start=1):
            emitter.text(f"{index}) {value_display(value, pattern.kennung)}")
    else:
        neu = [value for value in current if value not in previous]
        anzahl = len(neu)
        if neu:
            emitter.text(f"{anzahl} neu frei gewordene Kennzeichen ({instance.name}, {pattern.kennung})")
            for index, value in enumerate(neu, start=1):
                emitter.text(f"{index}) {value_display(value, pattern.kennung)}")
        else:
            emitter.text(f"keine neuen freien Kennzeichen ({instance.name}, {pattern.kennung})")
    state[key] = list(current)
    save_watch_state(state)
    emitter.data(
        {
            "stelle": _payload(instance, pattern.kennung),
            "ausgangsstand": baseline,
            "anzahl": anzahl,
            "neu": [
                {"kennzeichen": value_display(value, pattern.kennung), "wert": value}
                for value in neu
            ],
        }
    )
    return 0


def cmd_login(args: argparse.Namespace, emitter: Emitter) -> int:
    if args.zeigen:
        person = load_person()
        if person is None:
            emitter.text("Keine Personendaten gespeichert.")
            emitter.text("Nächster Schritt: `wunschkennzeichen login` ausführen.")
            emitter.data({"person": None})
            return 0
        masked = mask_person(person)
        for label, key in (
            ("Vorname", "vorname"),
            ("Nachname", "nachname"),
            ("Geburtsdatum", "geburtsdatum"),
            ("Straße", "strasse"),
            ("Hausnummer", "hausnummer"),
            ("Postleitzahl", "postleitzahl"),
            ("Ort", "ort"),
        ):
            emitter.text(f"{label}: {masked[key]}")
        emitter.data({"person": masked})
        return 0

    person = {}
    for key, label in PERSON_FIELDS:
        value = emitter.ask(f"{label}: ")
        if not value:
            raise InputError(
                "Login abgebrochen: Eingabe fehlt.",
                "Nächster Schritt: `wunschkennzeichen login` erneut starten.",
            )
        person[key] = value.strip()
    validate_person(person)
    save_person(person)
    emitter.text(
        "Personendaten gespeichert: "
        "~/.config/wunschkennzeichen-cli/person.json (0600)"
    )
    emitter.data({"person": mask_person(person), "gespeichert": True})
    return 0


def cmd_logout(args: argparse.Namespace, emitter: Emitter) -> int:
    removed = delete_file(person_path())
    if removed:
        emitter.text("Personendaten gelöscht.")
    else:
        emitter.text("Keine Personendaten gespeichert.")
    emitter.data({"entfernt": removed})
    return 0


def cmd_config_stelle(args: argparse.Namespace, emitter: Emitter) -> int:
    instance = _resolve_stelle(args.stelle, emitter.json_mode)
    config = load_config()
    config["stelle"] = instance.name
    save_config(config)
    emitter.text(f"Standardstelle gespeichert: {format_instance_line(instance)}")
    emitter.data({"stelle": _payload(instance)})
    return 0


def cmd_config_zeigen(args: argparse.Namespace, emitter: Emitter) -> int:
    instances = load_instances()
    config = load_config()
    name = config.get("stelle")
    instance = next((item for item in instances if item.name == name), None)
    if instance is None:
        instance = default_instance(instances)
        emitter.text(f"Standardstelle: nicht gesetzt (Standard: {format_instance_line(instance)})")
    else:
        emitter.text(f"Standardstelle: {format_instance_line(instance)}")
    has_person = load_person() is not None
    emitter.text("Personendaten: " + ("gespeichert" if has_person else "nicht gespeichert"))
    emitter.data(
        {
            "stelle": _payload(instance) if name else None,
            "personendaten_gespeichert": has_person,
        }
    )
    return 0


def cmd_reservieren(args: argparse.Namespace, emitter: Emitter) -> int:
    interactive = _interactive(emitter.json_mode)
    if not interactive and not args.confirm:
        raise InputError(
            "Ohne Terminal ist für reservieren --confirm nötig.",
            "Nächster Schritt: --confirm ergänzen, nachdem Stelle und Kennzeichen geprüft sind.",
        )
    instance = _resolve_stelle(args.stelle, emitter.json_mode)
    pattern = parse_pattern(
        args.kennzeichen, instance.unterscheidungszeichen, instance.kennung, instance.regel
    )
    if not pattern.is_exact:
        raise InputError(
            "reservieren braucht eine genaue Kombination ohne ? oder *.",
            'Nächster Schritt: zum Beispiel "PB-QA700" angeben.',
        )
    client = _client(instance)
    value, page = client.find_exact(pattern)
    display = value_display(pattern.normalized, pattern.kennung)
    if value is None:
        raise NotFoundError(
            f"{display} ist nicht frei ({instance.name}, {pattern.kennung}).",
            "Nächster Schritt: mit `wunschkennzeichen suche` ein anderes Muster suchen.",
        )
    person = require_person()
    form_page = client.select_result(page, value)
    fee = client.fee_text or "laut Seite nicht angegeben"
    emitter.text(f"Stelle: {instance.name} ({pattern.kennung})")
    emitter.text(f"Kennzeichen: {display}")
    emitter.text(f"Gebühr: {fee}")
    emitter.text(
        "Person: "
        f"{person['firstname']} {person['lastname']}, "
        f"{person['street']} {person['streetnr']}, "
        f"{person['zipcode']} {person['city']}"
    )
    if interactive:
        answer = emitter.ask("Reservierung verbindlich? [j/N] ")
        if answer.strip().lower() not in {"j", "ja", "y", "yes"}:
            emitter.text("Nicht reserviert.")
            emitter.data({"reserviert": False, "kennzeichen": display})
            return 0
    summary = client.submit_userdata(form_page, person)
    confirmed, number, valid_until, pdf_link = client.confirm_summary(summary)
    pdf_saved = None
    if args.pdf:
        if pdf_link:
            client.download_pdf(confirmed, pdf_link, args.pdf)
            pdf_saved = args.pdf
        else:
            emitter.text("Hinweis: Die Seite bietet keine PDF-Bestätigung an.")
    emitter.text("Reservierung bestätigt")
    emitter.text(f"Reservierungsnummer: {number}")
    emitter.text(f"Gültig bis: {valid_until}")
    emitter.data(
        {
            "reservierungsnummer": number,
            "gueltig_bis": valid_until,
            "pdf": pdf_saved,
            "kennzeichen": display,
            "stelle": _payload(instance, pattern.kennung),
        }
    )
    return 0


def _error(command: str, exc: WkzError, json_mode: bool) -> int:
    if json_mode:
        print(
            json.dumps(
                {
                    "befehl": command,
                    "ok": False,
                    "fehler": exc.message,
                    "naechster_schritt": exc.next_step,
                },
                ensure_ascii=False,
            )
        )
    else:
        print(f"Fehler: {exc.message}", file=sys.stderr)
        print(exc.next_step, file=sys.stderr)
    return exc.exit_code


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    command = _command_from_argv(argv)
    pre_json = "--json" in argv or not sys.stdout.isatty()
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
    except UsageError as exc:
        return _error(command, exc, pre_json)
    except SystemExit as exc:
        return int(exc.code or 0)
    if not getattr(args, "befehl", None):
        parser.print_help()
        return 0
    command = args.befehl
    emitter = Emitter(command, _json_mode(args, argv))
    try:
        return args.func(args, emitter)
    except WkzError as exc:
        return _error(command, exc, emitter.json_mode)
    except (KeyboardInterrupt, EOFError):
        return _error(
            command,
            InputError(
                "Abgebrochen.",
                "Nächster Schritt: Befehl erneut starten, wenn gewünscht.",
            ),
            emitter.json_mode,
        )
    except Exception as exc:  # noqa: BLE001 - niemals Traceback im Terminal
        return _error(
            command,
            WkzError(
                f"Unerwarteter Fehler: {type(exc).__name__}.",
                "Nächster Schritt: Aufruf prüfen oder ein Issue melden.",
            ),
            emitter.json_mode,
        )


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
