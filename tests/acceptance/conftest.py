"""Gemeinsame Helfer für die Akzeptanztests.

Die Tests starten das Werkzeug als Subprozess gegen den Fake-eKOL-Server aus
``tests/harness``. Temporäre Dateien liegen ausschließlich unter
``scratch/tmp`` im Repo, nie unter ``/tmp``.
"""

from __future__ import annotations

import json
import os
import pty
import re
import select
import shutil
import subprocess
import sys
import time
import uuid
from pathlib import Path
from types import SimpleNamespace

import pytest

REPO = Path(__file__).resolve().parents[2]
HARNESS = REPO / "tests" / "harness"
SCRATCH = REPO / "scratch" / "tmp"
UX_PATH = REPO / "docs" / "UX.md"
TOOL = "wunschkennzeichen"

if str(HARNESS) not in sys.path:
    sys.path.insert(0, str(HARNESS))

from fake_server import FakeServer  # noqa: E402
from ux_spec import Route, UxSpec, parse  # noqa: E402

ANSI_RE = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]")
NEXT_STEP_RE = re.compile(r"n(?:ä|ae)chst\w*\s+Schritt", re.IGNORECASE)

CREDENTIALS = {
    "WKZ_VORNAME": "Erika",
    "WKZ_NACHNAME": "Mustermann",
    "WKZ_GEBURTSDATUM": "01.01.1970",
    "WKZ_STRASSE": "Musterweg",
    "WKZ_HAUSNUMMER": "1",
    "WKZ_PLZ": "12345",
    "WKZ_ORT": "Musterstadt",
}


def strip_ansi(text: str) -> str:
    return ANSI_RE.sub("", text)


def ux_spec() -> UxSpec:
    spec = parse(UX_PATH)
    assert not spec.errors, spec.errors
    return spec


def make_spec(routes, formsteps=()) -> UxSpec:
    return UxSpec(
        meta=dict(ux_spec().meta),
        sessions=[],
        routes=list(routes),
        formsteps=list(formsteps),
        errors=[],
    )


def spec_with_result(
    result_fixture: str,
    extra_routes=(),
    status: int = 200,
    content_type: str = "text/html; charset=utf-8",
) -> UxSpec:
    """UX-Routen, aber der Ergebnis-POST liefert eine andere Fixture."""
    routes = []
    for route in ux_spec().routes:
        if route.method.upper() == "POST" and route.path == "/controller;jsessionid=R4":
            routes.append(
                Route(
                    method=route.method,
                    path=route.path,
                    response=result_fixture,
                    status=status,
                    content_type=content_type,
                    query_contains=route.query_contains,
                )
            )
        else:
            routes.append(route)
    routes.extend(extra_routes)
    return make_spec(routes)


def spec_with_first_response(
    result_fixture: str,
    status: int,
    content_type: str = "text/html; charset=utf-8",
) -> UxSpec:
    """Der erste GET der Sitzung antwortet mit dem angegebenen Status."""
    routes = [
        Route(
            method="GET",
            path="/",
            response=result_fixture,
            status=status,
            content_type=content_type,
        ),
        Route(
            method="GET",
            path="/wkz/",
            response=result_fixture,
            status=status,
            content_type=content_type,
        ),
    ]
    routes.extend(
        route
        for route in ux_spec().routes
        if route.method.upper() != "GET" or route.path not in {"/", "/wkz/"}
    )
    return make_spec(routes)


def cli_command() -> list[str]:
    exe = shutil.which(TOOL)
    if exe:
        return [exe]
    return [sys.executable, "-m", TOOL]


def make_env(server=None, home=None, extra=None) -> dict[str, str]:
    home_path = Path(home)
    env = dict(os.environ)
    for name in CREDENTIALS:
        env.pop(name, None)
    env.update(
        {
            "HOME": str(home_path),
            "XDG_CONFIG_HOME": str(home_path / ".config"),
            "XDG_DATA_HOME": str(home_path / ".local" / "share"),
            "XDG_STATE_HOME": str(home_path / ".local" / "state"),
            "XDG_CACHE_HOME": str(home_path / ".cache"),
            "TMPDIR": str(SCRATCH),
            "TEMP": str(SCRATCH),
            "TMP": str(SCRATCH),
            "PYTHONPATH": os.pathsep.join(
                part
                for part in (
                    str(REPO),
                    str(REPO / "src"),
                    str(HARNESS),
                    env.get("PYTHONPATH", ""),
                )
                if part
            ),
            "PYTHONUNBUFFERED": "1",
            "TERM": "xterm-256color",
            "LANG": "C.UTF-8",
            "LC_ALL": "C.UTF-8",
            "NO_COLOR": "1",
            "WUNSCHKENNZEICHEN_HEUTE": "2026-12-13",
        }
    )
    if server is not None:
        env["WUNSCHKENNZEICHEN_BASE_URL"] = server.base_url
    else:
        env.pop("WUNSCHKENNZEICHEN_BASE_URL", None)
    if extra:
        env.update({str(key): str(value) for key, value in extra.items()})
    return env


def run_cli(args, env, stdin_text: str | None = None, timeout: float = 40.0):
    kwargs = {
        "cwd": str(REPO),
        "env": env,
        "capture_output": True,
        "text": True,
        "timeout": timeout,
    }
    if stdin_text is None:
        kwargs["stdin"] = subprocess.DEVNULL
    else:
        kwargs["input"] = stdin_text
    return subprocess.run(cli_command() + list(args), **kwargs)


def _write_inputs(master: int, inputs) -> None:
    payload = "\n".join(str(value) for value in inputs) + "\n"
    try:
        os.write(master, payload.encode("utf-8"))
    except OSError:
        pass


def run_pty(
    args,
    env,
    inputs=(),
    wait_for: str | None = None,
    timeout: float = 40.0,
):
    """Startet das Werkzeug in einem echten PTY und liest die Ausgabe."""
    master, slave = pty.openpty()
    proc = subprocess.Popen(
        cli_command() + list(args),
        cwd=str(REPO),
        env=env,
        stdin=slave,
        stdout=slave,
        stderr=slave,
        close_fds=True,
        start_new_session=True,
    )
    os.close(slave)
    chunks: list[bytes] = []
    sent = False
    deadline = time.monotonic() + timeout
    try:
        if wait_for is None and inputs:
            _write_inputs(master, inputs)
            sent = True
        while True:
            if time.monotonic() > deadline:
                proc.kill()
                break
            ready, _, _ = select.select([master], [], [], 0.05)
            if ready:
                try:
                    data = os.read(master, 65536)
                except OSError:
                    data = b""
                if not data:
                    break
                chunks.append(data)
                if wait_for and not sent and wait_for.encode("utf-8") in b"".join(chunks):
                    _write_inputs(master, inputs or [""])
                    sent = True
            if proc.poll() is not None:
                while True:
                    ready, _, _ = select.select([master], [], [], 0.05)
                    if not ready:
                        break
                    try:
                        data = os.read(master, 65536)
                    except OSError:
                        break
                    if not data:
                        break
                    chunks.append(data)
                break
    finally:
        try:
            os.close(master)
        except OSError:
            pass
    code = proc.wait(timeout=5)
    output = strip_ansi(b"".join(chunks).decode("utf-8", "replace"))
    return SimpleNamespace(returncode=code, stdout=output, stderr=output, output=output)


def parse_json_text(text: str):
    clean = strip_ansi(text).strip()
    start = clean.find("{")
    end = clean.rfind("}")
    assert start >= 0 and end > start, f"kein JSON-Objekt in Ausgabe: {clean!r}"
    return json.loads(clean[start : end + 1])


def parse_json_stdout(result):
    return parse_json_text(result.stdout)


def combined(result) -> str:
    return (result.stdout or "") + (result.stderr or "")


def assert_no_traceback(result) -> None:
    text = combined(result)
    assert "Traceback (most recent call last)" not in text, text


def assert_next_step(result) -> None:
    text = combined(result)
    assert NEXT_STEP_RE.search(text), f"kein nächster Schritt in: {text!r}"


@pytest.fixture
def home():
    SCRATCH.mkdir(parents=True, exist_ok=True)
    path = SCRATCH / f"acceptance-{uuid.uuid4().hex}"
    path.mkdir()
    for relative in (".config", ".local/share", ".local/state", ".cache"):
        (path / relative).mkdir(parents=True, exist_ok=True)
    try:
        yield path
    finally:
        shutil.rmtree(path, ignore_errors=True)


__all__ = [
    "CREDENTIALS",
    "FakeServer",
    "REPO",
    "Route",
    "assert_next_step",
    "assert_no_traceback",
    "cli_command",
    "combined",
    "home",
    "make_env",
    "make_spec",
    "parse_json_stdout",
    "parse_json_text",
    "run_cli",
    "run_pty",
    "spec_with_first_response",
    "spec_with_result",
    "strip_ansi",
    "ux_spec",
]
