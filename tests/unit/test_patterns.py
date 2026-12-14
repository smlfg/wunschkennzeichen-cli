from __future__ import annotations

import pytest

from wunschkennzeichen.errors import InputError
from wunschkennzeichen.patterns import (
    digits_filter,
    format_display,
    letters_filter,
    normalize_value,
    parse_pattern,
    value_display,
)

KENNUNGEN = ["PB", "BÜR"]


def test_muster_mit_und_ohne_unterscheidungszeichen():
    mit = parse_pattern("PB QA 7??", KENNUNGEN, "PB")
    assert (mit.kennung, mit.letters, mit.digits) == ("PB", "QA", "7??")
    assert mit.matches("PB-QA700")

    ohne = parse_pattern("qa-700", KENNUNGEN, "PB")
    assert (ohne.kennung, ohne.letters, ohne.digits) == ("PB", "QA", "700")
    assert ohne.is_exact
    assert ohne.normalized == "PBQA700"


def test_stern_und_fragezeichen():
    alles = parse_pattern("*", KENNUNGEN, "PB")
    assert (alles.letters, alles.digits) == ("*", "*")
    assert alles.matches("PB-XY 1234")

    teil = parse_pattern("PB A? 7*", KENNUNGEN, "PB")
    assert teil.matches("PB-AB 700")
    assert not teil.matches("PB-XY 700")


def test_verbotene_kombination_und_laenge_lokal():
    with pytest.raises(InputError) as fehler:
        parse_pattern("PB SS 12", KENNUNGEN, "PB", "Regel der Stelle.")
    assert "SS" in fehler.value.message
    assert "Nächster Schritt" in fehler.value.next_step

    with pytest.raises(InputError):
        parse_pattern("PB QA 12345", KENNUNGEN, "PB")
    with pytest.raises(InputError):
        parse_pattern("PB QAX 12", KENNUNGEN, "PB")


def test_anzeige_und_normalisierung():
    assert normalize_value("pb-qa 700") == "PBQA700"
    assert value_display("PB-QA700", "PB") == "PB-QA 700"
    assert format_display("BÜR", "AB", "12") == "BÜR-AB 12"


def test_filter():
    assert digits_filter("777", "schnaps")
    assert not digits_filter("778", "schnaps")
    assert digits_filter("123", "auf")
    assert digits_filter("321", "ab")
    assert digits_filter("1221", "symmetrisch")
    assert digits_filter("1200", "glatt")
    assert digits_filter("1212", "zwilling")
    assert letters_filter("AA", "gleich")
    assert letters_filter("AB", "auf")
    assert not letters_filter("A", "gleich")
