"""Deterministic proofs for the fail-closed offline verify gate."""
from __future__ import annotations

import importlib.util
import json
import os
import shutil
import stat
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
GATE = REPO / "scripts" / "verify_gate.py"
HOOK = REPO / ".githooks" / "pre-push"
GATE_TIMEOUT = 480

COPY_IGNORE = shutil.ignore_patterns(
    ".git",
    "__pycache__",
    ".pytest_cache",
    "scratch",
    "*.egg-info",
    ".venv",
    "venv",
    "*.pyc",
    "build",
    "verdict.json",
    "verify-gate-report.json",
)


def load_gate_module():
    spec = importlib.util.spec_from_file_location("verify_gate", GATE)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run_gate_cli(
    *args: str,
    cwd: Path | None = None,
    env: dict[str, str] | None = None,
) -> tuple[subprocess.CompletedProcess[str], dict]:
    proc = subprocess.run(
        [sys.executable, str(GATE), *args],
        cwd=str(cwd or REPO),
        env=env,
        capture_output=True,
        text=True,
        timeout=GATE_TIMEOUT,
        check=False,
    )
    if not (proc.stdout or "").strip():
        raise AssertionError(
            f"verify_gate.py emitted empty stdout (exit {proc.returncode}); "
            "empty output is never success"
        )
    try:
        payload = json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        raise AssertionError(
            f"verify_gate.py did not emit JSON (exit {proc.returncode}):\n"
            f"stdout:\n{proc.stdout}\nstderr:\n{proc.stderr}"
        ) from exc
    return proc, payload


def check_named(payload: dict, name: str) -> dict:
    for item in payload["checks"]:
        if item["name"] == name:
            return item
    raise AssertionError(f"missing check {name}: {payload['checks']}")


def write_pytest_dir(path: Path, body: str) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    (path / "test_fixture.py").write_text(body, encoding="utf-8")
    return path


def fixture_args(unit: Path, acceptance: Path, harness: Path) -> list[str]:
    return [
        "--unit-dir",
        str(unit),
        "--acceptance-dir",
        str(acceptance),
        "--harness-dir",
        str(harness),
        "--skip-pii",
    ]


def passing_layers(tmp_path: Path) -> tuple[Path, Path, Path]:
    unit = write_pytest_dir(tmp_path / "unit", "def test_ok():\n    assert True\n")
    acceptance = write_pytest_dir(
        tmp_path / "acceptance", "def test_ok():\n    assert True\n"
    )
    harness = write_pytest_dir(tmp_path / "harness", "def test_ok():\n    assert True\n")
    return unit, acceptance, harness


def init_git_repo(repo: Path) -> None:
    subprocess.run(["git", "init", "-b", "main"], cwd=repo, check=True, capture_output=True)
    subprocess.run(
        ["git", "config", "user.email", "gate@example.test"],
        cwd=repo,
        check=True,
        capture_output=True,
    )
    subprocess.run(
        ["git", "config", "user.name", "gate"],
        cwd=repo,
        check=True,
        capture_output=True,
    )
    subprocess.run(
        ["git", "config", "commit.gpgsign", "false"],
        cwd=repo,
        check=True,
        capture_output=True,
    )


def isolated_hook_env(home: Path, repo: Path) -> dict[str, str]:
    env = {
        key: value
        for key, value in os.environ.items()
        if not key.startswith("GIT_")
    }
    env["HOME"] = str(home)
    env["XDG_CONFIG_HOME"] = str(home / "xdg-config")
    env["XDG_CACHE_HOME"] = str(home / "xdg-cache")
    env["GIT_DIR"] = str(repo / ".git")
    env["GIT_WORK_TREE"] = str(repo)
    env["GIT_AUTHOR_NAME"] = "verify-gate"
    env["GIT_AUTHOR_EMAIL"] = "verify-gate@example.com"
    env["GIT_COMMITTER_NAME"] = "verify-gate"
    env["GIT_COMMITTER_EMAIL"] = "verify-gate@example.com"
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    env["GIT_TERMINAL_PROMPT"] = "0"
    env["GIT_OPTIONAL_LOCKS"] = "0"
    Path(env["XDG_CONFIG_HOME"]).mkdir(parents=True, exist_ok=True)
    Path(env["XDG_CACHE_HOME"]).mkdir(parents=True, exist_ok=True)
    return env


def run_git(
    repo: Path, env: dict[str, str], *args: str, check: bool = True
) -> subprocess.CompletedProcess[str]:
    proc = subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )
    if check and proc.returncode != 0:
        raise AssertionError(
            f"git {' '.join(args)} failed ({proc.returncode}):\n{proc.stdout}\n{proc.stderr}"
        )
    return proc


def copy_worktree(dst: Path) -> None:
    shutil.copytree(REPO, dst, ignore=COPY_IGNORE)
    hook = dst / ".githooks" / "pre-push"
    if hook.is_file():
        hook.chmod(hook.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def init_clean_repo(repo: Path, env: dict[str, str]) -> None:
    init_env = dict(env)
    init_env.pop("GIT_DIR", None)
    init_env.pop("GIT_WORK_TREE", None)
    subprocess.run(
        ["git", "init", "-b", "main", str(repo)],
        capture_output=True,
        text=True,
        env=init_env,
        check=True,
    )
    run_git(repo, env, "config", "user.name", "verify-gate")
    run_git(repo, env, "config", "user.email", "verify-gate@example.com")
    run_git(repo, env, "config", "commit.gpgsign", "false")
    run_git(repo, env, "add", "-A")
    run_git(repo, env, "commit", "-m", "verify-gate snapshot")
    porcelain = run_git(repo, env, "status", "--porcelain")
    assert porcelain.stdout.strip() == "", porcelain.stdout


def materialize_hook_repo(tmp_path: Path) -> tuple[Path, Path, dict[str, str]]:
    home = tmp_path / "home"
    home.mkdir()
    repo = tmp_path / "repo"
    remote = tmp_path / "remote.git"
    copy_worktree(repo)
    env = isolated_hook_env(home, repo)
    init_clean_repo(repo, env)
    subprocess.run(
        ["git", "init", "--bare", "-b", "main", str(remote)],
        capture_output=True,
        text=True,
        env={k: v for k, v in env.items() if k not in {"GIT_DIR", "GIT_WORK_TREE"}},
        check=True,
    )
    run_git(repo, env, "remote", "add", "origin", str(remote))
    run_git(repo, env, "config", "core.hooksPath", ".githooks")
    return repo, remote, env


def test_pass_on_real_repo() -> None:
    proc, payload = run_gate_cli()
    assert proc.returncode == 0, proc.stderr + proc.stdout
    assert payload["verdict"] == "PASS"
    assert payload["code_identity"]["gate_sha256"]
    assert payload["code_identity"]["git_head"]
    assert payload["python"]
    assert payload["timestamp"]
    assert payload["counts"]["collected"] >= 3
    assert payload["counts"]["failed"] == 0
    unit = check_named(payload, "unit_tests")
    acceptance = check_named(payload, "acceptance_tests")
    harness = check_named(payload, "harness_tests")
    artifacts = check_named(payload, "tracked_artifacts")
    pii = check_named(payload, "pii_guard")
    identity = check_named(payload, "worktree_identity")
    assert unit["verdict"] == "PASS", unit
    assert acceptance["verdict"] == "PASS", acceptance
    assert harness["verdict"] == "PASS", harness
    assert artifacts["verdict"] == "PASS", artifacts
    assert pii["verdict"] == "PASS", pii
    assert identity["verdict"] == "PASS", identity
    assert unit["passed"] >= 1
    assert acceptance["passed"] >= 1
    assert harness["passed"] >= 1
    assert unit["failed"] == 0
    assert acceptance["failed"] == 0
    assert harness["failed"] == 0
    assert unit["skipped"] == 0
    assert acceptance["skipped"] == 0
    assert harness["skipped"] == 0


def test_fail_on_injected_failing_fixture(tmp_path: Path) -> None:
    unit, acceptance, harness = passing_layers(tmp_path)
    write_pytest_dir(acceptance, "def test_forced_fail():\n    assert False\n")
    proc, payload = run_gate_cli(*fixture_args(unit, acceptance, harness))
    assert proc.returncode == 1
    assert payload["verdict"] == "FAIL"
    layer = check_named(payload, "acceptance_tests")
    assert layer["verdict"] == "FAIL"
    assert layer["failed"] >= 1


def test_unknown_on_zero_tests(tmp_path: Path) -> None:
    unit = tmp_path / "unit"
    acceptance = tmp_path / "acceptance"
    harness = tmp_path / "harness"
    unit.mkdir()
    acceptance.mkdir()
    harness.mkdir()
    proc, payload = run_gate_cli(*fixture_args(unit, acceptance, harness))
    assert proc.returncode == 2
    assert payload["verdict"] == "UNKNOWN"
    layer = check_named(payload, "acceptance_tests")
    assert layer["verdict"] == "UNKNOWN"
    assert layer["collected"] == 0
    assert payload["verdict"] != "PASS"


def test_unknown_on_skip_is_not_pass(tmp_path: Path) -> None:
    unit, acceptance, harness = passing_layers(tmp_path)
    write_pytest_dir(
        acceptance,
        "import pytest\n\n"
        "@pytest.mark.skip(reason='gate proof: skip is not pass')\n"
        "def test_skipped():\n"
        "    assert True\n",
    )
    proc, payload = run_gate_cli(*fixture_args(unit, acceptance, harness))
    assert proc.returncode == 2
    assert payload["verdict"] != "PASS"
    layer = check_named(payload, "acceptance_tests")
    assert layer["verdict"] == "UNKNOWN"
    assert layer["skipped"] >= 1
    assert payload["verdict"] == "UNKNOWN"


def test_unknown_on_broken_or_missing_junit() -> None:
    gate = load_gate_module()
    try:
        gate.parse_junit_report("this is not xml")
        raise AssertionError("broken junit xml must raise")
    except ValueError:
        pass
    try:
        gate.parse_junit_report("<testsuites><testsuite tests='1'")
        raise AssertionError("truncated junit xml must raise")
    except ValueError:
        pass
    verdict, detail = gate.pytest_verdict(
        exit_code=0,
        counts=None,
        parse_error="junit xml parse error",
    )
    assert verdict == "UNKNOWN"
    assert verdict != "PASS"
    assert "junit" in detail

    missing_verdict, _ = gate.pytest_verdict(
        exit_code=0,
        counts=None,
        parse_error="pytest did not write junit xml",
    )
    assert missing_verdict == "UNKNOWN"

    empty_verdict, _ = gate.pytest_verdict(
        exit_code=0,
        counts=None,
        parse_error="pytest wrote an empty junit xml",
    )
    assert empty_verdict == "UNKNOWN"


def test_fail_on_tracked_artifact(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    init_git_repo(repo)
    (repo / "pyproject.toml").write_text("[project]\nname='gate-proof'\n", encoding="utf-8")
    artifact = repo / "pkg" / "build" / "lib" / "mod.py"
    artifact.parent.mkdir(parents=True)
    artifact.write_text("value = 1\n", encoding="utf-8")
    subprocess.run(
        ["git", "add", "-f", "pyproject.toml", str(artifact.relative_to(repo))],
        cwd=repo,
        check=True,
        capture_output=True,
    )
    subprocess.run(
        ["git", "commit", "-m", "track build artifact"],
        cwd=repo,
        check=True,
        capture_output=True,
    )
    unit, acceptance, harness = passing_layers(tmp_path / "layers")
    proc, payload = run_gate_cli(
        "--repo-root",
        str(repo),
        *fixture_args(unit, acceptance, harness),
        cwd=repo,
    )
    assert proc.returncode == 1
    assert payload["verdict"] == "FAIL"
    artifacts = check_named(payload, "tracked_artifacts")
    assert artifacts["verdict"] == "FAIL"
    assert artifacts["failed"] >= 1


def test_fail_on_tracked_pyc(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    init_git_repo(repo)
    (repo / "pyproject.toml").write_text("[project]\nname='gate-proof'\n", encoding="utf-8")
    pycache = repo / "pkg" / "__pycache__"
    pycache.mkdir(parents=True)
    tracked = pycache / "mod.cpython-312.pyc"
    tracked.write_bytes(b"not-real-bytecode")
    subprocess.run(
        ["git", "add", "-f", "pyproject.toml", str(tracked.relative_to(repo))],
        cwd=repo,
        check=True,
        capture_output=True,
    )
    subprocess.run(
        ["git", "commit", "-m", "track pyc"],
        cwd=repo,
        check=True,
        capture_output=True,
    )
    unit, acceptance, harness = passing_layers(tmp_path / "layers")
    proc, payload = run_gate_cli(
        "--repo-root",
        str(repo),
        *fixture_args(unit, acceptance, harness),
        cwd=repo,
    )
    assert proc.returncode == 1
    assert payload["verdict"] == "FAIL"
    artifacts = check_named(payload, "tracked_artifacts")
    assert artifacts["verdict"] == "FAIL"
    assert artifacts["failed"] >= 1


def test_exit_code_nonzero_for_fail_and_unknown() -> None:
    gate = load_gate_module()
    assert gate.exit_code_for("PASS") == 0
    assert gate.exit_code_for("FAIL") == 1
    assert gate.exit_code_for("UNKNOWN") == 2

    fail_checks = [
        {"name": "acceptance_tests", "verdict": "FAIL"},
        {"name": "harness_tests", "verdict": "PASS"},
    ]
    unknown_checks = [
        {"name": "acceptance_tests", "verdict": "UNKNOWN"},
        {"name": "harness_tests", "verdict": "PASS"},
    ]
    assert gate.aggregate_overall(fail_checks) == "FAIL"
    assert gate.aggregate_overall(unknown_checks) == "UNKNOWN"
    assert gate.exit_code_for(gate.aggregate_overall(fail_checks)) == 1
    assert gate.exit_code_for(gate.aggregate_overall(unknown_checks)) == 2


def test_pytest_addopts_collect_only_cannot_yield_vacuous_pass(tmp_path: Path) -> None:
    gate = load_gate_module()
    env_probe = gate.sanitized_base_env()
    assert "PYTEST_ADDOPTS" not in env_probe

    collect_only_xml = (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<testsuites name="pytest tests">'
        '<testsuite name="pytest" errors="0" failures="0" skipped="0" tests="0"/>'
        "</testsuites>"
    )
    counts, _skipped = gate.parse_junit_report(collect_only_xml)
    verdict, _detail = gate.pytest_verdict(exit_code=0, counts=counts)
    assert verdict == "UNKNOWN"
    assert counts["collected"] == 0

    unit, acceptance, harness = passing_layers(tmp_path)
    env = os.environ.copy()
    env["PYTEST_ADDOPTS"] = "--collect-only"
    proc, payload = run_gate_cli(*fixture_args(unit, acceptance, harness), env=env)
    layer = check_named(payload, "acceptance_tests")
    executed = int(layer.get("passed") or 0) > 0 and int(layer.get("collected") or 0) > 0
    if not executed:
        assert proc.returncode == 2
        assert payload["verdict"] == "UNKNOWN"
        assert payload["verdict"] != "PASS"
    else:
        assert layer["passed"] >= 1
        assert payload["verdict"] == "PASS"
        assert proc.returncode == 0


def test_network_sandbox_blocks_non_loopback() -> None:
    gate = load_gate_module()
    with __import__("tempfile").TemporaryDirectory(prefix="gate-net-") as raw:
        root = Path(raw)
        home = root / "home"
        tmp = root / "tmp"
        sandbox = root / "sandbox"
        home.mkdir()
        tmp.mkdir()
        gate.write_network_sandbox(sandbox)
        env = gate.isolated_env(REPO, home, tmp, sandbox)
        probe = (
            "import socket\n"
            "try:\n"
            "    socket.getaddrinfo('example.com', 80)\n"
            "except OSError:\n"
            "    raise SystemExit(0)\n"
            "raise SystemExit(1)\n"
        )
        proc = subprocess.run(
            [sys.executable, "-c", probe],
            cwd=str(root),
            env=env,
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
        assert proc.returncode == 0, proc.stdout + proc.stderr


def test_pre_push_hook_blocks_on_fail(tmp_path: Path) -> None:
    assert HOOK.is_file(), "missing .githooks/pre-push"
    repo, remote, env = materialize_hook_repo(tmp_path)

    failing = repo / "tests" / "acceptance" / "test_gate_forced_fail.py"
    failing.write_text("def test_forced_fail():\n    assert False\n", encoding="utf-8")
    run_git(repo, env, "add", "tests/acceptance/test_gate_forced_fail.py")
    run_git(repo, env, "commit", "-m", "introduce failing acceptance test")

    blocked = run_git(repo, env, "push", "origin", "HEAD:main", check=False)
    assert blocked.returncode != 0, blocked.stdout + blocked.stderr
    remote_refs = subprocess.run(
        ["git", "-C", str(remote), "show-ref"],
        capture_output=True,
        text=True,
        env={k: v for k, v in env.items() if k not in {"GIT_DIR", "GIT_WORK_TREE"}},
        check=False,
    )
    assert remote_refs.stdout.strip() == ""
