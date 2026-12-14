from __future__ import annotations

from pathlib import Path

from wunschkennzeichen.htmlform import parse_page, visible_text

REPO = Path(__file__).resolve().parents[2]
UX = REPO / "tests" / "fixtures" / "ux"


def page(name: str):
    html = (UX / name).read_text(encoding="utf-8")
    return parse_page(f"https://example.invalid/wkz/{name}", 200, html)


def test_info_und_logout():
    info = page("info.html")
    assert info.has_button("ACTION_INFOPAGE_NEXT")
    assert "Gebühr von" in info.text


def test_baum_kennungen_und_art():
    tree = page("tree.html")
    names = tree.button_names()
    assert any(name.endswith("||PB") for name in names)
    assert any("BÜR" in name for name in names)
    assert tree.has_button("ACTION_CHOICEAKZTYPE_NEXT")


def test_suchformular_felder():
    search = page("search.html")
    form = search.form
    assert form is not None
    assert "WKZSEARCH_CHARS" in form.fields
    assert "WKZSEARCH_NUMS" in form.fields
    assert form.has_button("ACTION_SEARCHPAGE_NEXT")
    assert "1 Buchstabe mit 3 oder 4 Ziffern" in search.text


def test_trefferliste_und_auswahl():
    result = page("result_99.html")
    options = result.form.options["WKZRESULTLIST_WKZ"]
    assert len(options) == 99
    assert options[0][0] == "PB-QA700"
    assert result.has_button("ACTION_WKZLISTPAGE_NEXT")


def test_personendatenformular():
    form_page = page("reservation_form.html")
    assert form_page.has_button("ACTION_USERDATA_NEXT")
    assert "USERDATA_SALUTATION" in form_page.form.options
    values = [value for value, _text, _selected in form_page.form.options["USERDATA_SALUTATION"]]
    assert "Herr" in values


def test_visible_text_ignoriert_skripte():
    assert visible_text("<p>Hallo</p><script>alert(1)</script>") == "Hallo"
