from __future__ import annotations

import json
import os

from wunschkennzeichen import config


def _use_home(monkeypatch, home):
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(home / ".config"))
    monkeypatch.setenv("XDG_STATE_HOME", str(home / ".local" / "state"))
    for name in config.PERSON_ENV:
        monkeypatch.delenv(name, raising=False)


def test_person_speichern_mit_rechten(monkeypatch, home):
    _use_home(monkeypatch, home)
    person = {
        "firstname": "Erika",
        "lastname": "Mustermann",
        "birthdate": "01.01.1970",
        "street": "Musterweg",
        "streetnr": "1",
        "zipcode": "12345",
        "city": "Musterstadt",
    }
    path = config.save_person(person)
    assert path == home / ".config" / "wunschkennzeichen-cli" / "person.json"
    assert oct(path.stat().st_mode & 0o777) == "0o600"
    assert oct(path.parent.stat().st_mode & 0o777) == "0o700"
    assert config.load_person()["firstname"] == "Erika"
    assert json.loads(path.read_text(encoding="utf-8"))["city"] == "Musterstadt"


def test_env_ueberschreibt_config_und_maskiert(monkeypatch, home):
    _use_home(monkeypatch, home)
    config.save_person(
        {
            "firstname": "Erika",
            "lastname": "Mustermann",
            "birthdate": "1970-01-01",
            "street": "Musterweg",
            "streetnr": "1",
            "zipcode": "12345",
            "city": "Musterstadt",
        }
    )
    monkeypatch.setenv("WKZ_VORNAME", "Max")
    person = config.load_person()
    assert person["firstname"] == "Max"
    assert person["birthdate"] == "01.01.1970"
    masked = config.mask_person(person)
    assert masked["vorname"].startswith("M")
    assert masked["geburtsdatum"] == "01.01.****"


def test_config_und_watch_zustand(monkeypatch, home):
    _use_home(monkeypatch, home)
    config.save_config({"stelle": "Kreis Paderborn"})
    assert config.load_config()["stelle"] == "Kreis Paderborn"
    assert oct(config.config_path().stat().st_mode & 0o777) == "0o600"

    key = config.watch_key("Kreis Paderborn", "PBQA7")
    config.save_watch_state({key: ["PB-QA700"]})
    assert config.load_watch_state()[key] == ["PB-QA700"]
    assert oct(config.watch_path().stat().st_mode & 0o777) == "0o600"
    assert oct(config.watch_path().parent.stat().st_mode & 0o777) == "0o700"
