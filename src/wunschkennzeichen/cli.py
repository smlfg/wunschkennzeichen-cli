"""Kommandozeile für wunschkennzeichen (Gerüst, wird schrittweise ergänzt)."""

from __future__ import annotations

import argparse
import sys

from . import __version__


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="wunschkennzeichen",
        description="Freie Wunschkennzeichen bei eKOL-WKZ-Zulassungsstellen suchen.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return parser


def main(argv: list[str] | None = None) -> int:
    build_parser().parse_args(argv)
    return 0


if __name__ == "__main__":
    sys.exit(main())
