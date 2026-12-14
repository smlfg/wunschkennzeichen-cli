"""Stateful eKOL-WKZ-Client: Info, Baum, Suche, Treffer und Reservierung."""

from __future__ import annotations

import re
import time
from dataclasses import dataclass, field
from urllib.parse import parse_qsl, urlencode, urljoin, urlsplit, urlunsplit

import requests

from . import __version__
from .errors import (
    CaptchaError,
    CloudflareError,
    InputError,
    NetworkError,
    NotFoundError,
    SessionError,
    SourceError,
)
from .htmlform import Page, parse_page, visible_text
from .instances import Instance
from .patterns import Pattern, normalize_value

BASE_URL_ENV = "WUNSCHKENNZEICHEN_BASE_URL"
USER_AGENT = (
    f"wunschkennzeichen-cli/{__version__} "
    "(+https://github.com/smlfg/wunschkennzeichen-cli)"
)
COUNT_RE = re.compile(r"(\d+)\s+gefundene\s+freie\s+Kennzeichen", re.I)
NO_RESULTS_RE = re.compile(
    r"Es konnten keine freien Kennzeichen gefunden werden", re.I
)
INVALID_LETTERS_RE = re.compile(
    r"Kennzeichen\s+Buchstaben:\s*([^<.\n]+?)(?:\.|$)", re.I
)
INVALID_NUMBERS_RE = re.compile(
    r"Kennzeichen\s+Ziffern:\s*([^<.\n]+?)(?:\.|$)", re.I
)
NEXT_TEXT_RE = re.compile(r"n(?:ä|ae)chste\s+Seite", re.I)
ART_TOKENS = {
    "elektro": ("ELEKTRO",),
    "saison": ("SAISON",),
    "historisch": ("HISTORISCH",),
    "motorrad": ("MOTORRAD", "KRAFTZWEIRAD", "KRAD", "ZWEIRAD"),
}


@dataclass
class ParsedResult:
    count: int
    options: list[tuple[str, str]]
    has_next: bool = False
    next_href: str | None = None
    no_results: bool = False


@dataclass
class SearchOutcome:
    hits: list[str] = field(default_factory=list)
    displays: dict[str, str] = field(default_factory=dict)
    source_count: int = 0
    capped: bool = False
    rule: str = ""


def build_base_url(instance: Instance, override: str | None) -> str:
    parts = urlsplit(override if override else instance.base_url)
    if override and (not parts.scheme or not parts.netloc):
        raise InputError(
            f"{BASE_URL_ENV} ist keine gültige URL: {override!r}.",
            f"Nächster Schritt: {BASE_URL_ENV} auf http(s)://… setzen oder entfernen.",
        )
    existing = parse_qsl(parts.query, keep_blank_values=True)
    keys = {key for key, _value in existing}
    merged = list(existing)
    instance_query = parse_qsl(urlsplit(instance.base_url).query, keep_blank_values=True)
    if instance.licenseidentifier and "LICENSEIDENTIFIER" not in keys:
        merged.append(("LICENSEIDENTIFIER", instance.licenseidentifier))
        keys.add("LICENSEIDENTIFIER")
    for key, value in instance_query:
        if key not in keys:
            merged.append((key, value))
            keys.add(key)
    return urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(merged), parts.fragment))


def _charset_from(html: str, header: str) -> str:
    match = re.search(r"charset\s*=\s*['\"]?([\w-]+)", header or "", re.I)
    if match:
        return match.group(1)
    match = re.search(r"<meta[^>]+charset\s*=\s*['\"]?([\w-]+)", html[:4000], re.I)
    if match:
        return match.group(1)
    match = re.search(r"accept-charset\s*=\s*['\"]([^'\"]+)", html[:8000], re.I)
    if match:
        return match.group(1).split()[0]
    return "utf-8"


def _encode(data: dict[str, str], charset: str) -> dict[str, str] | bytes:
    normalized = (charset or "utf-8").lower()
    if normalized in {"utf-8", "utf8"}:
        return data
    try:
        encoded = urlencode(list(data.items()), encoding=charset, errors="strict")
    except (LookupError, UnicodeEncodeError):
        return data
    return encoded.encode("ascii")


class EkzClient:
    def __init__(self, instance: Instance, timeout: float = 20.0, base_override: str | None = None):
        self.instance = instance
        self.timeout = timeout
        self.base_url = build_base_url(instance, base_override)
        self.url = self.base_url
        self.session = requests.Session()
        self.session.headers.update(
            {
                "User-Agent": USER_AGENT,
                "Accept": "text/html,application/xhtml+xml",
                "Accept-Language": "de-DE,de;q=0.9",
            }
        )
        self.rule = instance.regel
        self.fee_text = ""
        self._last_request = 0.0

    # ------------------------------------------------------------------ HTTP
    def _throttle(self, url: str) -> None:
        parts = urlsplit(url)
        if parts.hostname in {"127.0.0.1", "localhost", "::1"}:
            return
        wait = 1.0 - (time.monotonic() - self._last_request)
        if wait > 0:
            time.sleep(wait)
        self._last_request = time.monotonic()

    def _decode(self, response: requests.Response) -> str:
        raw = response.content
        header = response.headers.get("Content-Type", "")
        probe = raw[:12000].decode("latin-1", "replace")
        charset = _charset_from(probe, header) or "utf-8"
        try:
            return raw.decode(charset, "replace")
        except LookupError:
            return raw.decode("utf-8", "replace")

    def _request(
        self,
        method: str,
        url: str,
        data: dict[str, str] | None = None,
        charset: str = "utf-8",
    ) -> Page:
        self._throttle(url)
        payload = _encode(data, charset) if data is not None else None
        headers = None
        if isinstance(payload, bytes):
            headers = {
                "Content-Type": f"application/x-www-form-urlencoded; charset={charset}"
            }
        try:
            response = self.session.request(
                method,
                url,
                data=payload,
                headers=headers,
                timeout=self.timeout,
                allow_redirects=False,
            )
        except requests.exceptions.RequestException as exc:
            raise NetworkError(
                f"Keine Verbindung zur Zulassungsstelle: {type(exc).__name__}.",
                "Nächster Schritt: Internetverbindung prüfen und später erneut versuchen.",
            ) from None
        body = self._decode(response)
        self.url = response.url
        self._raise_status(response, body)
        page = parse_page(response.url, response.status_code, body)
        self._detect(page)
        return page

    def _raise_status(self, response: requests.Response, body: str) -> None:
        status = response.status_code
        if status in {301, 302, 303, 307, 308}:
            raise NotFoundError(
                "nicht gefunden: Die Zulassungsstelle leitet auf eine andere Seite um.",
                f"Nächster Schritt: Im Browser prüfen: {self.base_url}",
            )
        if status in {404, 410}:
            raise NotFoundError(
                "nicht gefunden: Die Zulassungsstelle kennt die Seite nicht.",
                f"Nächster Schritt: Stelle im Browser prüfen: {self.base_url}",
            )
        if status in {401, 403}:
            mitigated = response.headers.get("cf-mitigated", "")
            if mitigated or "just a moment" in body.lower():
                raise CloudflareError(
                    "Cloudflare blockiert den Zugriff auf diese Zulassungsstelle.",
                    f"Nächster Schritt: Im Browser öffnen: {self.base_url}",
                )
            raise NotFoundError(
                "nicht gefunden: Der Zugriff wurde von der Zulassungsstelle verweigert.",
                f"Nächster Schritt: Im Browser prüfen: {self.base_url}",
            )
        if status >= 500:
            raise SourceError(
                "Die Zulassungsstelle antwortet gerade nicht (HTTP "
                f"{status}).",
                "Nächster Schritt: Später erneut versuchen.",
            )
        if status >= 400:
            raise NotFoundError(
                f"nicht gefunden: Die Zulassungsstelle antwortet mit HTTP {status}.",
                f"Nächster Schritt: Stelle im Browser prüfen: {self.base_url}",
            )
        if not 200 <= status < 300:
            raise NotFoundError(
                f"nicht gefunden: Unerwarteter HTTP-Status {status}.",
                f"Nächster Schritt: Stelle im Browser prüfen: {self.base_url}",
            )
        ctype = (response.headers.get("Content-Type", "") or "").lower()
        if ctype and "html" not in ctype and "xml" not in ctype:
            raise NotFoundError(
                "nicht gefunden: Die Antwort ist kein HTML (falscher Inhaltstyp).",
                f"Nächster Schritt: Stelle im Browser prüfen: {self.base_url}",
            )

    def _detect(self, page: Page) -> None:
        text = page.text
        lower = text.lower()
        raw_lower = page.html.lower()
        if (
            "sicherheitsabfrage" in lower
            or "verificationcode" in raw_lower
            or "captcha_userinput" in raw_lower
        ):
            raise CaptchaError(
                "Diese Zulassungsstelle verlangt eine Sicherheitsabfrage; sie wird nicht umgangen.",
                f"Nächster Schritt: Im Browser öffnen: {self.base_url}",
            )
        if "just a moment" in lower or "cloudflare" in raw_lower:
            raise CloudflareError(
                "Cloudflare blockiert den Zugriff auf diese Zulassungsstelle.",
                f"Nächster Schritt: Im Browser öffnen: {self.base_url}",
            )
        if "zugriff" in lower and "verweigert" in lower:
            raise SessionError(
                "Die Anwendung hat den Zugriff für die aktuelle Aktion verweigert.",
                "Nächster Schritt: Erneut versuchen; bei Wiederholung später erneut.",
            )
        if "suche fehlgeschlagen" in lower:
            raise SourceError(
                "Zulassungsstelle antwortet gerade nicht (Suche fehlgeschlagen).",
                "Nächster Schritt: Später erneut versuchen; die Quelle meldet ein "
                "Fachverfahrensproblem.",
            )
        invalid = INVALID_LETTERS_RE.search(text) or INVALID_NUMBERS_RE.search(text)
        if invalid:
            message = " ".join(invalid.group(1).split())
            raise InputError(
                f"Die Zulassungsstelle lehnt das Kennzeichen ab: {message}",
                f"Nächster Schritt: {self.rule or 'Andere Buchstaben/Ziffern wählen.'}",
            )
        if "nicht gefunden" in lower and page.title.lower().startswith("nicht gefunden"):
            raise NotFoundError(
                "nicht gefunden: Die angeforderte Kennzeichenseite existiert nicht.",
                f"Nächster Schritt: Stelle im Browser prüfen: {self.base_url}",
            )

    # ------------------------------------------------------------------ Seiten
    def get_base(self) -> Page:
        if self.instance.status == "captcha":
            raise CaptchaError(
                "Diese Zulassungsstelle verlangt eine Sicherheitsabfrage; sie wird nicht umgangen.",
                f"Nächster Schritt: Im Browser öffnen: {self.instance.browser_url}",
            )
        if self.instance.status == "cloudflare":
            raise CloudflareError(
                "Diese Zulassungsstelle ist durch Cloudflare geschützt.",
                f"Nächster Schritt: Im Browser öffnen: {self.instance.browser_url}",
            )
        return self._request("GET", self.base_url)

    def submit(
        self,
        page: Page,
        button: str,
        overrides: dict[str, str] | None = None,
        drop: tuple[str, ...] = (),
    ) -> Page:
        form = page.form
        if form is None or not form.action:
            raise SourceError(
                f"Unbekannte Seite bei der Zulassungsstelle (Titel: {page.title or '?'}).",
                f"Nächster Schritt: Seite im Browser prüfen: {page.url}",
            )
        data = dict(form.fields)
        for name in form.checkbox_names:
            if name == "AGREEMENT_ACCEPTUI" and name not in data:
                data[name] = "on"
        data.update(overrides or {})
        for name in drop:
            data.pop(name, None)
        data[button] = form.buttons.get(button, "")
        action = urljoin(page.url, form.action)
        return self._request("POST", action, data, form.charset or "utf-8")

    def _unknown(self, page: Page, what: str) -> SourceError:
        return SourceError(
            f"Unbekannte Seite statt {what} (Titel: {page.title or '?'}).",
            f"Nächster Schritt: Seite im Browser prüfen: {page.url}",
        )

    def accept_info(self, page: Page) -> Page:
        if page.has_button("ACTION_INFOPAGE_NEXT"):
            self._read_fee(page)
            page = self.submit(page, "ACTION_INFOPAGE_NEXT")
        if any("ACTION_EKOLTREEITEM" in name for name in page.button_names()):
            return page
        if page.form and "WKZSEARCH_CHARS" in page.form.fields:
            return page
        raise self._unknown(page, "der Kennzeichenart oder Suche")

    def _read_fee(self, page: Page) -> None:
        match = re.search(
            r"Geb(?:ü|ue)hr von\s*([0-9.,]+)\s*Euro.*?zuz(?:ü|ue)glich\s*([0-9.,]+)\s*Euro",
            page.text,
            re.I,
        )
        if match:
            self.fee_text = (
                f"{match.group(1)} Euro zuzüglich {match.group(2)} Euro Reservierung"
            )

    def _available_kennungen(self, page: Page) -> list[str]:
        found: list[str] = []
        for name in page.button_names():
            match = re.search(r"\|\|([A-ZÄÖÜ]+)(?:_|$)", name.upper())
            if match and match.group(1) not in found:
                found.append(match.group(1))
        for alt in re.findall(r'alt="([A-ZÄÖÜ]+)-', page.html, re.I):
            if alt.upper() not in found:
                found.append(alt.upper())
        return found

    @staticmethod
    def _art_matches(name: str, kennung: str, art: str) -> bool:
        upper = name.upper()
        if f"||{kennung.upper()}_" not in upper:
            return False
        if art == "saison":
            return "SAISON" in upper and "HISTORISCH" not in upper
        if art == "historisch":
            return "HISTORISCH" in upper and "SAISON" not in upper
        return any(token in upper for token in ART_TOKENS.get(art, ()))

    def select_art(self, page: Page, kennung: str, art: str = "normal") -> Page:
        form = page.form
        if form is None:
            raise self._unknown(page, "des Kennzeichenart-Baums")
        buttons = list(form.buttons)
        root = next(
            (name for name in buttons if re.search(rf"\|\|{re.escape(kennung)}$", name, re.I)),
            None,
        )
        if art != "normal":
            art_button = next(
                (name for name in buttons if self._art_matches(name, kennung, art)),
                None,
            )
            if art_button:
                return self.submit(page, art_button)
            if not root:
                raise InputError(
                    f"Kennzeichenart '{art}' gibt es bei {self.instance.name} nicht.",
                    "Nächster Schritt: --art normal verwenden oder andere Stelle wählen.",
                )
            page = self.submit(page, root)
            art_button = next(
                (name for name in page.button_names() if self._art_matches(name, kennung, art)),
                None,
            )
            if art_button is None:
                raise InputError(
                    f"Kennzeichenart '{art}' gibt es bei {self.instance.name} nicht.",
                    "Nächster Schritt: --art normal verwenden oder andere Stelle wählen.",
                )
            return self.submit(page, art_button)
        if root:
            return self.submit(page, root)
        if any(
            re.search(rf"\|\|{re.escape(kennung)}_", name, re.I) for name in buttons
        ):
            return page
        available = self._available_kennungen(page)
        raise InputError(
            f"Unterscheidungszeichen {kennung} gibt es bei {self.instance.name} nicht.",
            "Nächster Schritt: Verfügbar: "
            + (", ".join(available) if available else ", ".join(self.instance.unterscheidungszeichen))
            + ".",
        )

    def open_search(self, page: Page) -> Page:
        if page.has_button("ACTION_CHOICEAKZTYPE_NEXT"):
            page = self.submit(page, "ACTION_CHOICEAKZTYPE_NEXT")
        if page.form and "WKZSEARCH_CHARS" in page.form.fields:
            return page
        raise self._unknown(page, "des Suchformulars")

    def _option_for(self, page: Page, field: str, keywords: tuple[str, ...]) -> str | None:
        form = page.form
        if form is None:
            return None
        for value, text, _selected in form.options.get(field, []):
            if any(keyword in text.lower() for keyword in keywords):
                return value
        return None

    def submit_search(
        self,
        page: Page,
        pattern: Pattern,
        buchstaben: str | None = None,
        ziffern: str | None = None,
    ) -> Page:
        form = page.form
        if form is None or "WKZSEARCH_CHARS" not in form.fields:
            raise self._unknown(page, "des Suchformulars")
        overrides = {
            "WKZSEARCH_CHARS": pattern.letters,
            "WKZSEARCH_NUMS": pattern.digits,
        }
        if buchstaben:
            value = self._option_for(page, "WKZSEARCH_SPECIALCHARS", {
                "gleich": ("gleiche",),
                "auf": ("aufsteigend",),
                "ab": ("absteigend",),
            }[buchstaben])
            if value is None:
                raise InputError(
                    f"Filter --buchstaben {buchstaben} wird von dieser Stelle nicht angeboten.",
                    "Nächster Schritt: Filter weglassen oder andere Stelle wählen.",
                )
            overrides["WKZSEARCH_SPECIALCHARS"] = value
        if ziffern:
            value = self._option_for(page, "WKZSEARCH_SPECIALNUMS", {
                "schnaps": ("schnaps",),
                "auf": ("aufsteigend",),
                "ab": ("absteigend",),
                "symmetrisch": ("symmetrisch",),
                "glatt": ("glatt",),
                "zwilling": ("zwilling",),
            }[ziffern])
            if value is None:
                raise InputError(
                    f"Filter --ziffern {ziffern} wird von dieser Stelle nicht angeboten.",
                    "Nächster Schritt: Filter weglassen oder andere Stelle wählen.",
                )
            overrides["WKZSEARCH_SPECIALNUMS"] = value
        if not page.has_button("ACTION_SEARCHPAGE_NEXT"):
            raise self._unknown(page, "der Suchseite")
        return self.submit(page, "ACTION_SEARCHPAGE_NEXT", overrides=overrides)

    def _rule_from(self, page: Page) -> str:
        match = re.search(
            r'id="id_wkzsuche_charlengthlist"[^>]*>(.*?)</ul>', page.html, re.I | re.S
        )
        if not match:
            return self.rule
        items = [
            " ".join(visible_text(item).split())
            for item in re.findall(r"<li[^>]*>(.*?)</li>", match.group(1), re.I | re.S)
        ]
        items = [item for item in items if item]
        forbidden = re.search(
            r"Umlaute[^<]*nicht erlaubt", page.text, re.I
        )
        text = "; ".join(items)
        if forbidden:
            text = f"{text}; {forbidden.group(0)}" if text else forbidden.group(0)
        return text or self.rule

    def _parse_result(self, page: Page) -> ParsedResult:
        form = page.form
        options: list[tuple[str, str]] = []
        if form is not None:
            for name, values in form.options.items():
                if "WKZRESULTLIST" in name.upper():
                    options.extend((value, text) for value, text, _selected in values)
        counts = [int(value) for value in COUNT_RE.findall(page.text)]
        count = max(counts) if counts else None
        no_results = bool(NO_RESULTS_RE.search(page.text))
        if no_results and not options:
            return ParsedResult(count=0, options=[], no_results=True)
        if not options and count is None:
            raise self._unknown(page, "der Trefferliste")
        if count is None:
            count = len(options)
        href = self._next_href(page.html)
        has_next = bool(href) or (
            bool(NEXT_TEXT_RE.search(page.text))
            and page.has_button("ACTION_WKZLISTPAGE_NEXT")
        )
        return ParsedResult(
            count=count,
            options=options,
            has_next=has_next,
            next_href=href,
            no_results=False,
        )

    @staticmethod
    def _next_href(html: str) -> str | None:
        for tag in re.findall(r"<a\b[^>]*>", html, re.I | re.S):
            if not re.search(r"\brel\s*=\s*['\"]?next", tag, re.I):
                continue
            match = re.search(r"\bhref\s*=\s*['\"]([^'\"]+)", tag, re.I)
            if match:
                return match.group(1)
        return None

    def _next_page(self, page: Page, parsed: ParsedResult) -> Page:
        if parsed.next_href:
            return self._request("GET", urljoin(page.url, parsed.next_href))
        return self.submit(
            page,
            "ACTION_WKZLISTPAGE_NEXT",
            drop=("WKZRESULTLIST_WKZ",),
        )

    def _search_to_results(
        self,
        pattern: Pattern,
        art: str = "normal",
        buchstaben: str | None = None,
        ziffern: str | None = None,
    ) -> tuple[Page, str]:
        page = self.get_base()
        page = self.accept_info(page)
        page = self.select_art(page, pattern.kennung, art)
        page = self.open_search(page)
        rule = self._rule_from(page)
        self.rule = rule
        page = self.submit_search(page, pattern, buchstaben, ziffern)
        return page, rule

    def _start_search(
        self,
        pattern: Pattern,
        art: str = "normal",
        buchstaben: str | None = None,
        ziffern: str | None = None,
    ) -> tuple[Page, str]:
        try:
            return self._search_to_results(pattern, art, buchstaben, ziffern)
        except SessionError:
            self.session.cookies.clear()
            self._last_request = 0.0
            try:
                return self._search_to_results(pattern, art, buchstaben, ziffern)
            except SessionError as exc:
                raise SessionError(
                    exc.message,
                    "Nächster Schritt: Erneut versuchen; bei Wiederholung später "
                    "erneut oder im Browser öffnen.",
                ) from None

    def search(
        self,
        pattern: Pattern,
        art: str = "normal",
        buchstaben: str | None = None,
        ziffern: str | None = None,
        limit: int = 20,
    ) -> SearchOutcome:
        page, rule = self._start_search(pattern, art, buchstaben, ziffern)
        hits: list[str] = []
        displays: dict[str, str] = {}
        seen: set[str] = set()
        source_count = 0
        capped = False
        pages = 0
        while True:
            parsed = self._parse_result(page)
            source_count = max(source_count, parsed.count)
            if parsed.count >= 100:
                capped = True
            if parsed.no_results:
                break
            for value, text in parsed.options:
                normalized = normalize_value(value)
                if normalized in seen:
                    continue
                seen.add(normalized)
                if pattern.matches(value) and pattern.matches_filters(
                    value, buchstaben, ziffern
                ):
                    hits.append(value)
                    displays[value] = text
            if len(hits) >= limit or not parsed.has_next:
                break
            pages += 1
            if pages > 10:
                break
            page = self._next_page(page, parsed)
        return SearchOutcome(
            hits=hits,
            displays=displays,
            source_count=source_count,
            capped=capped,
            rule=rule,
        )

    def find_exact(self, pattern: Pattern) -> tuple[str | None, Page]:
        page, _rule = self._start_search(pattern)
        parsed = self._parse_result(page)
        if parsed.no_results:
            return None, page
        wanted = pattern.normalized
        for value, _text in parsed.options:
            if normalize_value(value) == wanted:
                return value, page
        return None, page

    # --------------------------------------------------------- Reservierung
    def select_result(self, page: Page, value: str) -> Page:
        form = page.form
        if form is None or "WKZRESULTLIST_WKZ" not in form.fields:
            raise self._unknown(page, "der Trefferauswahl")
        if not page.has_button("ACTION_WKZLISTPAGE_NEXT"):
            raise self._unknown(page, "des Weiter-Knopfs der Trefferliste")
        return self.submit(
            page,
            "ACTION_WKZLISTPAGE_NEXT",
            overrides={"WKZRESULTLIST_WKZ": value},
        )

    def submit_userdata(self, page: Page, person: dict[str, str]) -> Page:
        form = page.form
        if form is None or "USERDATA_FIRSTNAME" not in form.fields:
            raise self._unknown(page, "des Personendatenformulars")
        overrides = {
            "USERDATA_SALUTATION": person.get("salutation") or "Herr",
            "USERDATA_TITLE": person.get("title", ""),
            "USERDATA_FIRSTNAME": person["firstname"],
            "USERDATA_LASTNAME": person["lastname"],
            "USERDATA_LASTNAME2": person.get("lastname2", ""),
            "USERDATA_BIRTHDATE": person.get("birthdate", ""),
            "USERDATA_BIRTHPLACE": person.get("birthplace", ""),
            "USERDATA_STREET": person["street"],
            "USERDATA_STREETNR": person["streetnr"],
            "USERDATA_STREETNRCHAR": person.get("streetnrchar", ""),
            "USERDATA_ZIPCODE": person["zipcode"],
            "USERDATA_CITY": person["city"],
        }
        if not page.has_button("ACTION_USERDATA_NEXT"):
            raise self._unknown(page, "des Weiter-Knopfs der Personendaten")
        response = self.submit(page, "ACTION_USERDATA_NEXT", overrides=overrides)
        if not response.has_button("ACTION_SUMMARY_NEXT"):
            raise self._unknown(response, "der Zusammenfassung")
        return response

    def confirm_summary(self, page: Page) -> tuple[Page, str, str, str | None]:
        if not page.has_button("ACTION_SUMMARY_NEXT"):
            raise self._unknown(page, "der Zusammenfassungsseite")
        page = self.submit(page, "ACTION_SUMMARY_NEXT")
        number, valid_until = self._confirmation(page)
        pdf = self._pdf_link(page)
        return page, number, valid_until, pdf

    @staticmethod
    def _confirmation(page: Page) -> tuple[str, str]:
        number = re.search(
            r"Reservierungsnummer\s*:\s*([A-Za-z0-9\-/]+)", page.text, re.I
        )
        valid = re.search(
            r"G(?:ü|ue)ltig\s+bis\s*:\s*([0-9.]{6,12})", page.text, re.I
        )
        if not number:
            raise SourceError(
                "Die Bestätigung enthält keine Reservierungsnummer.",
                f"Nächster Schritt: Seite im Browser prüfen: {page.url}",
            )
        return number.group(1), valid.group(1) if valid else ""

    @staticmethod
    def _pdf_link(page: Page) -> str | None:
        for tag in re.findall(r"<a\b[^>]*>.*?</a>", page.html, re.I | re.S):
            text = visible_text(tag).lower()
            if "pdf" not in text and "reservierungsbest" not in text:
                continue
            href = re.search(r"\bhref\s*=\s*['\"]([^'\"]+)", tag, re.I)
            if href:
                return href.group(1)
        return None

    def download_pdf(self, page: Page, href: str, target: str) -> None:
        url = urljoin(page.url, href)
        self._throttle(url)
        try:
            response = self.session.get(url, timeout=self.timeout, allow_redirects=False)
        except requests.exceptions.RequestException as exc:
            raise NetworkError(
                f"PDF konnte nicht geladen werden: {type(exc).__name__}.",
                "Nächster Schritt: Später erneut versuchen.",
            ) from None
        if response.status_code != 200:
            raise SourceError(
                f"PDF konnte nicht geladen werden (HTTP {response.status_code}).",
                "Nächster Schritt: Reservierung im Browser prüfen.",
            )
        with open(target, "wb") as handle:
            handle.write(response.content)
