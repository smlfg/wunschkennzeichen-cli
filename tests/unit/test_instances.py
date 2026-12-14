from __future__ import annotations

import pytest

from wunschkennzeichen.errors import InputError
from wunschkennzeichen.instances import (
    format_instance_line,
    load_instances,
    resolve_instance,
    search_instances,
    suggestions,
)


def test_liste_und_anzeige():
    instances = load_instances()
    assert len(instances) >= 5
    paderborn = resolve_instance("Paderborn", instances)
    assert paderborn.name == "Kreis Paderborn"
    assert (
        format_instance_line(paderborn)
        == "Kreis Paderborn (PB, BÜR) – ekol.kreis-paderborn.de/wkz/"
    )


def test_typfehler_und_fremdname():
    assert search_instances("pader", load_instances())[0].name == "Kreis Paderborn"
    assert search_instances("Paderbon", load_instances())[0].name == "Kreis Paderborn"
    peine = search_instances("Peine", load_instances())
    assert peine and peine[0].name == "Landkreis Peine"
    assert all(instance.name != "Kreis Paderborn" for instance in peine)


def test_mehrdeutigkeit_und_vorschlag():
    with pytest.raises(InputError):
        resolve_instance("kreis", load_instances())
    assert "Kreis Paderborn" in suggestions("Paderbon", load_instances())
