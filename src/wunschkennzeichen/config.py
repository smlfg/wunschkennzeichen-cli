"""Config-, Login- und Watch-Zustand unter XDG-Pfaden mit engen Rechten."""

from __future__ import annotations

import json
import os
import re
from pathlib import Path

from .errors import InputError, MissingLoginError

APP_DIR = "wunschkennzeichen-cli"
PERSON_ENV = {
    "WKZ_VORNAME": "firstname",
    "WKZ_NACHNAME": "lastname",
    "WKZ_GEBURTSDATUM": "birthdate",
    "WKZ_STRASSE": "street",
    "WKZ_HAUSNUMMER": "streetnr",
    "WKZ_PLZ": "zipcode",
    "WKZ_ORT": "city",
}
REQUIRED_PERSON = ("firstname", "lastname", "street", "streetnr", "zipcode", "city")


def _home() -> Path:
    return Path(os.environ.get("HOME") or Path.home())


def config_dir() -> Path:
    base = os.environ.get("XDG_CONFIG_HOME")
    return (Path(base) if base else _home() / ".config") / APP_DIR


def state_dir() -> Path:
    base = os.environ.get("XDG_STATE_HOME")
    return (Path(base) if base else _home() / ".local" / "state") / APP_DIR


def person_path() -> Path:
    return config_dir() / "person.json"


def config_path() -> Path:
    return config_dir() / "config.json"


def watch_path() -> Path:
    return state_dir() / "watch.json"


def ensure_dir(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True, mode=0o700)
    try:
        os.chmod(path, 0o700)
    except OSError:
        pass


def read_json(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def write_json(path: Path, data: dict) -> None:
    ensure_dir(path.parent)
    payload = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    flags = os.O_WRONLY | os.O_CREAT | os.O_TRUNC
    fd = os.open(path, flags, 0o600)
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            fd = -1
            handle.write(payload)
    finally:
        if fd >= 0:
            os.close(fd)


def delete_file(path: Path) -> bool:
    try:
        path.unlink()
        return True
    except FileNotFoundError:
        return False
    except OSError:
        return False


def normalize_birthdate(value: str) -> str:
    match = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})", value.strip())
    if match:
        return f"{match.group(3)}.{match.group(2)}.{match.group(1)}"
    return value.strip()


def load_person() -> dict | None:
    person = dict(read_json(person_path()))
    for env_name, key in PERSON_ENV.items():
        value = os.environ.get(env_name)
        if value:
            person[key] = value.strip()
    if person.get("birthdate"):
        person["birthdate"] = normalize_birthdate(str(person["birthdate"]))
    if all(str(person.get(key, "")).strip() for key in REQUIRED_PERSON):
        return {key: str(value) for key, value in person.items()}
    return None


def require_person() -> dict:
    person = load_person()
    if person is None:
        raise MissingLoginError(
            "Personendaten fehlen – bitte `wunschkennzeichen login` ausführen.",
            "Nächster Schritt: `wunschkennzeichen login` ausführen oder "
            "WKZ_VORNAME, WKZ_NACHNAME, WKZ_STRASSE, WKZ_HAUSNUMMER, WKZ_PLZ "
            "und WKZ_ORT setzen.",
        )
    return person


def save_person(person: dict) -> Path:
    path = person_path()
    write_json(path, person)
    return path


def mask(value: str, keep: int = 1) -> str:
    value = str(value or "")
    if not value:
        return ""
    if len(value) <= keep:
        return value[0] + "*"
    return value[:keep] + "*" * (len(value) - keep)


def mask_person(person: dict) -> dict:
    birthdate = str(person.get("birthdate", ""))
    if re.fullmatch(r"\d{2}\.\d{2}\.\d{4}", birthdate):
        birthdate = birthdate[:6] + "****"
    elif birthdate:
        birthdate = mask(birthdate)
    return {
        "vorname": mask(person.get("firstname", "")),
        "nachname": mask(person.get("lastname", "")),
        "geburtsdatum": birthdate,
        "strasse": mask(person.get("street", "")),
        "hausnummer": mask(person.get("streetnr", "")),
        "postleitzahl": mask(person.get("zipcode", ""), keep=2),
        "ort": mask(person.get("city", "")),
    }


def load_config() -> dict:
    return read_json(config_path())


def save_config(config: dict) -> Path:
    path = config_path()
    write_json(path, config)
    return path


def watch_key(instance_name: str, pattern: str) -> str:
    return f"{instance_name}|{pattern.upper()}"


def load_watch_state() -> dict:
    data = read_json(watch_path())
    muster = data.get("muster")
    return muster if isinstance(muster, dict) else {}


def save_watch_state(muster: dict) -> None:
    write_json(watch_path(), {"version": 1, "muster": muster})


def validate_person(person: dict) -> None:
    birthdate = str(person.get("birthdate", "")).strip()
    if birthdate and not re.fullmatch(r"\d{2}\.\d{2}\.\d{4}", birthdate):
        raise InputError(
            "Geburtsdatum bitte als TT.MM.JJJJ angeben.",
            "Nächster Schritt: `wunschkennzeichen login` erneut ausführen.",
        )
    if person.get("zipcode") and not re.fullmatch(r"\d{5}", str(person["zipcode"])):
        raise InputError(
            "Postleitzahl bitte fünfstellig angeben.",
            "Nächster Schritt: `wunschkennzeichen login` erneut ausführen.",
        )
