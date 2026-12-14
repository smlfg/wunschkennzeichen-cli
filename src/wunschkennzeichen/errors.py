"""Fehlerklassen mit genau einem Exit-Code je Klasse."""

from __future__ import annotations


class WkzError(Exception):
    """Basis für alle erwarteten Fehler; nie als Traceback ausgeben."""

    exit_code = 1

    def __init__(self, message: str, next_step: str = ""):
        super().__init__(message)
        self.message = message
        self.next_step = next_step or "Hilfe: wunschkennzeichen --help"


class InputError(WkzError):
    """Ungültige Eingabe oder mehrdeutige/unbekannte Stelle."""

    exit_code = 2


class UsageError(InputError):
    """Aufruffehler aus argparse; wird wie eine Eingabe behandelt."""


class NotFoundError(WkzError):
    """Quelle antwortet mit 404/410/Redirect oder falschem Inhalt."""

    exit_code = 1


class SourceError(WkzError):
    """Quelle meldet einen fachlichen Fehler oder ein Backend-Problem."""

    exit_code = 1


class SessionError(WkzError):
    """Die eKOL-Sitzung/der Token ist abgelaufen."""

    exit_code = 1


class CaptchaError(WkzError):
    """Die Stelle verlangt eine Sicherheitsabfrage (nie umgehen)."""

    exit_code = 1


class CloudflareError(CaptchaError):
    """Cloudflare-Challenge; nur Browser-URL nennen."""

    exit_code = 1


class NetworkError(WkzError):
    """Keine HTTP-Antwort: DNS, Verbindung, TLS oder Timeout."""

    exit_code = 3


class MissingLoginError(WkzError):
    """Für die schreibende Aktion fehlen Personendaten."""

    exit_code = 4
