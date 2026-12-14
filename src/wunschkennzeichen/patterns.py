"""Muster für Wunschkennzeichen: parsen, prüfen, anzeigen und filtern."""

from __future__ import annotations

import re
from dataclasses import dataclass

from .errors import InputError

FORBIDDEN = ("HJ", "KZ", "NS", "SA", "SS")
LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZÄÖÜ"
LOCAL_RE = re.compile(r"^([A-ZÄÖÜ?*]*)([0-9?*]*)$")
SEPARATORS = re.compile(r"[\s\-./]+")
ALLOWED_INPUT = re.compile(r"[^A-ZÄÖÜ0-9?*\s\-./]")

BUCHSTABEN_KEYWORDS = {
    "gleich": ("gleiche",),
    "auf": ("aufsteigend",),
    "ab": ("absteigend",),
}

ZIFFERN_KEYWORDS = {
    "schnaps": ("schnaps",),
    "auf": ("aufsteigend",),
    "ab": ("absteigend",),
    "symmetrisch": ("symmetrisch",),
    "glatt": ("glatt",),
    "zwilling": ("zwilling",),
}


@dataclass
class Pattern:
    kennung: str
    letters: str
    digits: str
    raw: str = ""
    regel: str = ""

    @property
    def is_exact(self) -> bool:
        return "?" not in self.letters + self.digits and "*" not in self.letters + self.digits

    @property
    def normalized(self) -> str:
        return self.kennung + self.letters.replace("*", "") + self.digits.replace("*", "")

    def regex(self) -> re.Pattern[str]:
        return re.compile(
            "^"
            + re.escape(self.kennung)
            + _part_regex(self.letters, LETTERS)
            + _part_regex(self.digits, "0123456789")
            + "$"
        )

    def matches(self, value: str) -> bool:
        return bool(self.regex().fullmatch(normalize_value(value, self.kennung)))

    def matches_filters(self, value: str, buchstaben: str | None, ziffern: str | None) -> bool:
        letters, digits = split_value(value, self.kennung)
        if buchstaben and not letters_filter(letters, buchstaben):
            return False
        if ziffern and not digits_filter(digits, ziffern):
            return False
        return True

    def display(self) -> str:
        return format_display(self.kennung, self.letters, self.digits)


def _part_regex(part: str, alphabet: str) -> str:
    klass = f"[{re.escape(alphabet)}]"
    out = []
    for char in part:
        if char == "?":
            out.append(klass)
        elif char == "*":
            out.append(klass + "*")
        else:
            out.append(re.escape(char))
    return "".join(out)


def tokens_for(text: str) -> list[str]:
    cleaned = ALLOWED_INPUT.sub(" ", text.upper())
    return [token for token in SEPARATORS.split(cleaned.strip()) if token]


def parse_pattern(text: str, kennungen: list[str], default_kennung: str, regel: str = "") -> Pattern:
    if not text or not text.strip():
        raise InputError("Kein Muster angegeben.", "Muster wie \"PB QA 7??\" angeben.")
    cleaned = ALLOWED_INPUT.sub(" ", text.upper()).strip()
    tokens = [token for token in SEPARATORS.split(cleaned) if token]
    if not tokens:
        raise InputError("Das Muster enthält keine Buchstaben oder Ziffern.", "Muster wie \"PB QA 7??\" angeben.")

    known = {item.upper() for item in kennungen}
    kennung = default_kennung.upper()
    if len(tokens) >= 2 and tokens[0].upper() in known:
        kennung = tokens[0].upper()
        local = "".join(tokens[1:])
    elif len(tokens) == 1:
        token = tokens[0]
        matched = None
        for candidate in sorted(known, key=len, reverse=True):
            if token.startswith(candidate) and len(token) > len(candidate):
                matched = candidate
                break
        if matched:
            kennung = matched
            local = token[len(matched):]
        elif token in known:
            raise InputError(
                f"Nach \"{token}\" fehlen Buchstaben und Ziffern.",
                "Muster wie \"PB QA 7??\" angeben.",
            )
        else:
            local = token
    else:
        local = "".join(tokens)

    if local == "*":
        letters, digits = "*", "*"
    else:
        match = LOCAL_RE.fullmatch(local)
        if not match:
            raise InputError(
                f"Ungültiges Muster \"{text}\".",
                "Nur Buchstaben, Ziffern, ? und * verwenden, z. B. \"PB QA 7??\".",
            )
        letters, digits = match.group(1), match.group(2)
    if not letters and not digits:
        raise InputError(
            f"Das Muster \"{text}\" enthält keine Buchstaben oder Ziffern.",
            "Muster wie \"PB QA 7??\" angeben.",
        )
    if not letters:
        letters = "*"
    if not digits:
        digits = "*"

    validate(letters, digits, regel)
    return Pattern(kennung=kennung, letters=letters, digits=digits, raw=text, regel=regel)


def _rule_step(regel: str, fallback: str) -> str:
    return "Nächster Schritt: " + (regel or fallback)


def validate(letters: str, digits: str, regel: str = "") -> None:
    literal_letters = letters.replace("?", "").replace("*", "")
    if len(letters) > 2:
        raise InputError(
            "Zu viele Buchstaben im Muster.",
            _rule_step(regel, "Ein oder zwei Buchstaben vor den Ziffern angeben."),
        )
    if len(digits) > 4:
        raise InputError(
            "Zu viele Ziffern im Muster (höchstens vier).",
            _rule_step(regel, "Höchstens vier Ziffern angeben, z. B. \"PB QA 7??\"."),
        )
    if any(char in literal_letters for char in "ÄÖÜ"):
        raise InputError(
            "Umlaute sind in Kennzeichen nicht erlaubt.",
            _rule_step(regel, "Buchstaben A-Z ohne Umlaute verwenden."),
        )
    for pair in FORBIDDEN:
        if pair in literal_letters:
            raise InputError(
                f"Die Buchstabenkombination {pair} ist nicht erlaubt.",
                _rule_step(regel, "Andere Buchstaben wählen; HJ, KZ, NS, SA und SS sind gesperrt."),
            )



def normalize_value(value: str, kennung: str = "") -> str:
    upper = value.upper()
    return re.sub(r"[^A-ZÄÖÜ0-9]", "", upper)


def split_value(value: str, kennung: str) -> tuple[str, str]:
    normalized = normalize_value(value)
    prefix = kennung.upper()
    rest = normalized[len(prefix):] if normalized.startswith(prefix) else normalized
    match = re.fullmatch(r"([A-ZÄÖÜ]*)([0-9]*)", rest)
    if not match:
        return "", ""
    return match.group(1), match.group(2)


def format_display(kennung: str, letters: str, digits: str) -> str:
    letters = letters.replace("*", "").replace("?", "")
    digits = digits.replace("*", "").replace("?", "")
    middle = f"{letters} " if letters else ""
    return f"{kennung}-{middle}{digits}".strip()


def value_display(value: str, kennung: str) -> str:
    letters, digits = split_value(value, kennung)
    if not letters and not digits:
        return value
    return format_display(kennung, letters, digits)


def letters_filter(letters: str, option: str) -> bool:
    if len(letters) < 2:
        return False
    if option == "gleich":
        return len(set(letters)) == 1
    if option == "auf":
        return all(ord(a) + 1 == ord(b) for a, b in zip(letters, letters[1:]))
    if option == "ab":
        return all(ord(a) - 1 == ord(b) for a, b in zip(letters, letters[1:]))
    return True


def digits_filter(digits: str, option: str) -> bool:
    if not digits:
        return False
    if option == "schnaps":
        return len(digits) >= 2 and len(set(digits)) == 1
    if option == "auf":
        return len(digits) >= 2 and all(
            ord(a) + 1 == ord(b) for a, b in zip(digits, digits[1:])
        )
    if option == "ab":
        return len(digits) >= 2 and all(
            ord(a) - 1 == ord(b) for a, b in zip(digits, digits[1:])
        )
    if option == "symmetrisch":
        return len(digits) >= 2 and digits == digits[::-1]
    if option == "glatt":
        return len(digits) >= 2 and digits.endswith("0")
    if option == "zwilling":
        return len(digits) >= 2 and len(digits) % 2 == 0 and digits[: len(digits) // 2] == digits[len(digits) // 2:]
    return True
