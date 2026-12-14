"""Unit-Tests schreiben ausschließlich unter repo/scratch/tmp."""

from __future__ import annotations

import shutil
import uuid
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
SCRATCH = REPO / "scratch" / "tmp"


@pytest.fixture
def home():
    SCRATCH.mkdir(parents=True, exist_ok=True)
    path = SCRATCH / f"unit-{uuid.uuid4().hex}"
    path.mkdir()
    for relative in (".config", ".local/share", ".local/state", ".cache"):
        (path / relative).mkdir(parents=True, exist_ok=True)
    try:
        yield path
    finally:
        shutil.rmtree(path, ignore_errors=True)
