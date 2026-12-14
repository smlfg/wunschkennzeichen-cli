from __future__ import annotations

from types import SimpleNamespace

from wunschkennzeichen.client import EkzClient, build_base_url


def instance(**kwargs):
    data = {
        "name": "Teststelle",
        "base_url": "https://example.invalid/wkz/",
        "licenseidentifier": None,
        "unterscheidungszeichen": ["XX"],
        "orte": [],
        "status": "ok",
        "regel": "",
    }
    data.update(kwargs)
    return SimpleNamespace(**data)


def test_build_base_url_haengt_licenseidentifier_an():
    aachen = instance(licenseidentifier="aachen_staedteregion_default")
    assert (
        build_base_url(aachen, None)
        == "https://example.invalid/wkz/?LICENSEIDENTIFIER=aachen_staedteregion_default"
    )


def test_build_base_url_behaelt_bestehende_query():
    peine = instance(base_url="https://example.invalid/wkz/?renderer=responsive")
    assert build_base_url(peine, None) == "https://example.invalid/wkz/?renderer=responsive"


def test_build_base_url_override_ergaenzt_licenseidentifier():
    aachen = instance(licenseidentifier="aachen_staedteregion_default")
    assert (
        build_base_url(aachen, "https://kfz.example.invalid/wkz/")
        == "https://kfz.example.invalid/wkz/?LICENSEIDENTIFIER=aachen_staedteregion_default"
    )


def test_client_nutzt_licenseidentifier_ohne_override():
    aachen = instance(licenseidentifier="aachen_staedteregion_default")
    client = EkzClient(aachen)
    assert "LICENSEIDENTIFIER=aachen_staedteregion_default" in client.base_url


def test_post_mit_cp1252_setzt_content_type(monkeypatch):
    client = EkzClient(instance())
    captured = {}

    def fake_request(method, url, **kwargs):
        captured.update(kwargs)
        return SimpleNamespace(
            content=b"<!DOCTYPE html><html><body>OK</body></html>",
            headers={"Content-Type": "text/html; charset=Cp1252"},
            status_code=200,
            url=url,
        )

    monkeypatch.setattr(client.session, "request", fake_request)
    client._request("POST", "https://example.invalid/wkz/controller", {"name": "Müller"}, "Cp1252")

    assert isinstance(captured["data"], bytes)
    assert captured["headers"]["Content-Type"] == (
        "application/x-www-form-urlencoded; charset=Cp1252"
    )
