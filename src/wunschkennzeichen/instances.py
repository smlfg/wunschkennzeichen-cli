"""Mitgelieferte Zulassungsstellen und menschliche Namenssuche."""

from __future__ import annotations

import difflib
import json
import unicodedata
from dataclasses import dataclass, field
from importlib import resources
from pathlib import Path
from urllib.parse import urlsplit

from .errors import InputError


@dataclass
class Instance:
    name: str
    orte: list[str]
    unterscheidungszeichen: list[str]
    base_url: str
    licenseidentifier: str | None = None
    status: str = "ok"
    regel: str = ""
    extra: dict = field(default_factory=dict)

    @property
    def kennung(self) -> str:
        return self.unterscheidungszeichen[0] if self.unterscheidungszeichen else ""

    @property
    def host_path(self) -> str:
        parts = urlsplit(self.base_url)
        path = parts.path or "/"
        if not path.endswith("/"):
            path += "/"
        return f"{parts.netloc}{path}"

    @property
    def browser_url(self) -> str:
        return self.base_url

    def labels(self) -> list[str]:
        return [self.name, *self.orte, *self.unterscheidungszeichen]

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "orte": list(self.orte),
            "unterscheidungszeichen": list(self.unterscheidungszeichen),
            "base_url": self.base_url,
            "licenseidentifier": self.licenseidentifier,
            "status": self.status,
            "regel": self.regel,
        }


def normalize(text: str) -> str:
    text = text.lower().replace("ß", "ss")
    text = unicodedata.normalize("NFKD", text)
    text = "".join(char for char in text if not unicodedata.combining(char))
    text = text.replace("ä", "a").replace("ö", "o").replace("ü", "u")
    return " ".join(text.split())


def _data_file() -> Path:
    try:
        return Path(resources.files("wunschkennzeichen") / "data" / "instanzen.json")
    except (AttributeError, ModuleNotFoundError, TypeError):  # pragma: no cover
        return Path(__file__).with_name("data") / "instanzen.json"


def load_instances() -> list[Instance]:
    raw = json.loads(_data_file().read_text(encoding="utf-8"))
    result = []
    for item in raw:
        result.append(
            Instance(
                name=str(item["name"]),
                orte=[str(value) for value in item.get("orte", [])],
                unterscheidungszeichen=[
                    str(value) for value in item.get("unterscheidungszeichen", [])
                ],
                base_url=str(item["base_url"]),
                licenseidentifier=item.get("licenseidentifier"),
                status=str(item.get("status", "ok")),
                regel=str(item.get("regel", "")),
                extra={key: value for key, value in item.items() if key not in {
                    "name", "orte", "unterscheidungszeichen", "base_url",
                    "licenseidentifier", "status", "regel",
                }},
            )
        )
    if not result:  # pragma: no cover - Datenfehler
        raise InputError("Die Instanzliste ist leer.", "Installation prüfen.")
    return result


def _field_score(query: str, field: str) -> float:
    if not field:
        return 0.0
    if query == field:
        return 100.0
    if any(token.startswith(query) for token in field.split()):
        return 90.0
    if query in field:
        return 80.0
    if len(query) >= 4:
        ratio = difflib.SequenceMatcher(None, query, field).ratio()
        if ratio >= 0.82:
            return 60.0 + ratio * 10.0
    return 0.0


def search_instances(query: str | None, instances: list[Instance] | None = None) -> list[Instance]:
    items = instances if instances is not None else load_instances()
    if not query or not query.strip():
        return list(items)
    needle = normalize(query)
    scored: list[tuple[float, Instance]] = []
    for instance in items:
        best = max((_field_score(needle, normalize(label)) for label in instance.labels()), default=0.0)
        if best > 0:
            scored.append((best, instance))
    scored.sort(key=lambda pair: (-pair[0], pair[1].name))
    return [instance for _score, instance in scored]


def suggestions(query: str, instances: list[Instance] | None = None) -> list[str]:
    items = instances if instances is not None else load_instances()
    needle = normalize(query)
    pool: list[tuple[str, str]] = []
    for instance in items:
        for label in instance.labels():
            pool.append((normalize(label), instance.name))
    names = [item[0] for item in pool]
    close = difflib.get_close_matches(needle, names, n=5, cutoff=0.5)
    result: list[str] = []
    for name in close:
        for normalized_label, instance_name in pool:
            if normalized_label == name and instance_name not in result:
                result.append(instance_name)
                break
    if not result:
        result = [instance.name for instance in items[:3]]
    return result


def resolve_instance(
    query: str | None,
    instances: list[Instance] | None = None,
    default_name: str | None = None,
) -> Instance:
    items = instances if instances is not None else load_instances()
    if not query or not query.strip():
        if default_name:
            for instance in items:
                if normalize(instance.name) == normalize(default_name):
                    return instance
        return items[0] if items else None
    matches = search_instances(query, items)
    if not matches:
        raise InputError(
            f"Zulassungsstelle \"{query}\" nicht gefunden.",
            "Nächster Schritt: `wunschkennzeichen stellen` zeigt alle Stellen; "
            f"ähnlich: {', '.join(suggestions(query, items))}.",
        )
    if len(matches) == 1:
        return matches[0]
    raise InputError(
        f"Zulassungsstelle \"{query}\" ist mehrdeutig: "
        + ", ".join(instance.name for instance in matches[:8])
        + ".",
        "Nächster Schritt: genaueren Ort, Kreis oder ein Unterscheidungszeichen angeben.",
    )


def format_instance_line(instance: Instance) -> str:
    kennungen = ", ".join(instance.unterscheidungszeichen)
    return f"{instance.name} ({kennungen}) – {instance.host_path}"


def default_instance(instances: list[Instance] | None = None) -> Instance:
    items = instances if instances is not None else load_instances()
    return items[0]
