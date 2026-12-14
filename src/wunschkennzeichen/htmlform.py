"""Kleiner HTML-Formularparser für den eKOL-WKZ-Ablauf (Standardbibliothek)."""

from __future__ import annotations

from dataclasses import dataclass, field
from html.parser import HTMLParser


@dataclass
class Form:
    action: str = ""
    method: str = "post"
    charset: str = ""
    form_id: str = ""
    fields: dict[str, str] = field(default_factory=dict)
    buttons: dict[str, str] = field(default_factory=dict)
    checkbox_names: set[str] = field(default_factory=set)
    options: dict[str, list[tuple[str, str, bool]]] = field(default_factory=dict)

    def has_button(self, name: str) -> bool:
        return name in self.buttons


@dataclass
class Page:
    url: str
    status: int
    html: str
    text: str
    title: str
    forms: list[Form] = field(default_factory=list)

    @property
    def form(self) -> Form | None:
        return choose_form(self.forms)

    def button_names(self) -> list[str]:
        form = self.form
        return list(form.buttons) if form else []

    def has_button(self, name: str) -> bool:
        form = self.form
        return bool(form and form.has_button(name))


class _FormParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.forms: list[Form] = []
        self._form: Form | None = None
        self._select: str | None = None
        self._option: tuple[str, str, bool] | None = None
        self._textarea: str | None = None
        self._textarea_parts: list[str] = []
        self._title = ""
        self._in_title = False
        self._skip_depth = 0

    def handle_starttag(self, tag: str, attrs) -> None:
        tag = tag.lower()
        values = {name.lower(): (value if value is not None else "") for name, value in attrs}
        if tag in {"script", "style"}:
            self._skip_depth += 1
            return
        if self._skip_depth:
            return
        if tag == "title":
            self._in_title = True
            return
        if tag == "form":
            self._form = Form(
                action=values.get("action", ""),
                method=(values.get("method", "post") or "post").lower(),
                charset=values.get("accept-charset", ""),
                form_id=values.get("id", ""),
            )
            self.forms.append(self._form)
            return
        if self._form is None:
            return
        if tag == "input":
            name = values.get("name", "").strip()
            if not name:
                return
            kind = (values.get("type", "text") or "text").lower()
            value = values.get("value", "")
            if kind in {"submit", "button", "reset", "image"}:
                self._form.buttons[name] = value
                return
            if kind in {"checkbox", "radio"}:
                self._form.checkbox_names.add(name)
                if "checked" in values:
                    self._form.fields[name] = value or "on"
                return
            self._form.fields[name] = value
            return
        if tag == "select":
            self._select = values.get("name", "").strip()
            if self._select:
                self._form.options.setdefault(self._select, [])
            return
        if tag == "option" and self._select:
            value = values.get("value", "")
            self._option = [value, "", "selected" in values]  # type: ignore[assignment]
            return
        if tag == "textarea":
            self._textarea = values.get("name", "").strip()
            self._textarea_parts = []
            return
        if tag == "button":
            name = values.get("name", "").strip()
            if name:
                self._form.buttons[name] = values.get("value", "")

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag in {"script", "style"}:
            if self._skip_depth:
                self._skip_depth -= 1
            return
        if self._skip_depth:
            return
        if tag == "title":
            self._in_title = False
            return
        if tag == "option" and self._form is not None and self._select and self._option:
            value, text, selected = self._option
            self._form.options[self._select].append((value, text.strip(), selected))
            self._option = None
            return
        if tag == "select" and self._form is not None and self._select:
            options = self._form.options.get(self._select, [])
            chosen = next((item for item in options if item[2]), None)
            if chosen is None and options:
                chosen = options[0]
            if chosen is not None:
                self._form.fields[self._select] = chosen[0]
            self._select = None
            return
        if tag == "textarea" and self._form is not None and self._textarea:
            self._form.fields[self._textarea] = "".join(self._textarea_parts)
            self._textarea = None
            self._textarea_parts = []
            return
        if tag == "form":
            self._form = None
            return

    def handle_data(self, data: str) -> None:
        if self._skip_depth:
            return
        if self._in_title:
            self._title += data
            return
        if self._option is not None:
            self._option[1] += data
        if self._textarea is not None:
            self._textarea_parts.append(data)


def choose_form(forms: list[Form]) -> Form | None:
    if not forms:
        return None
    for form in reversed(forms):
        if form.form_id == "cssconstants_contextform":
            return form
    for form in reversed(forms):
        if form.action:
            return form
    return forms[-1]


def parse_page(url: str, status: int, html: str) -> Page:
    parser = _FormParser()
    try:
        parser.feed(html)
        parser.close()
    except Exception:  # noqa: BLE001 - defektes HTML darf nicht crashen
        pass
    return Page(
        url=url,
        status=status,
        html=html,
        text=visible_text(html),
        title=" ".join(parser._title.split()),
        forms=parser.forms,
    )


class _TextParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self._skip = 0

    def handle_starttag(self, tag, attrs) -> None:
        if tag.lower() in {"script", "style"}:
            self._skip += 1

    def handle_endtag(self, tag) -> None:
        if tag.lower() in {"script", "style"} and self._skip:
            self._skip -= 1

    def handle_data(self, data) -> None:
        if not self._skip:
            self.parts.append(data)


def visible_text(html: str) -> str:
    parser = _TextParser()
    try:
        parser.feed(html)
        parser.close()
    except Exception:  # noqa: BLE001
        pass
    return " ".join(" ".join(parser.parts).split())
