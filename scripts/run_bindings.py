#!/usr/bin/env python3
"""Run the integration suite once per `ocx.sh/ocx/cli` binding of `[group.test.tools]`.

Usage: run_bindings.py [--registry-free] [--task <task executable>]

Each run resolves the binding's binary with `task test:binary` and runs `uv run pytest tests/integration` with:
  OCX_SDK_TEST_BINARY  the binding's binary
  OCX_SDK_TEST_EXPECT  accept or refuse (see binding_plan.py)
  OCX_SDK_TEST_CORE    the tested core version of pyproject.toml
For an accepted binding the binary's directory also leads PATH and OCX_BINARY_PIN names the binary:
`ocx exec -- task ...` runs under an outer ocx that pins itself, and the SDK reads the pin before PATH.
With --registry-free the tests marked `registry` are left out; the caller then needs no container.
Exit 0 when every run passed, 1 otherwise. A run that selects no test (pytest exit 5) is a failure.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from collections.abc import Callable, Mapping
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import binding_plan

ROOT = Path(__file__).resolve().parents[1]
Runner = Callable[..., "subprocess.CompletedProcess[str]"]


def run(
    cmd: list[str], env: Mapping[str, str] | None = None, cwd: Path | None = None, capture: bool = False
) -> subprocess.CompletedProcess[str]:
    """Run a command; the completed process."""
    try:
        return subprocess.run(cmd, env=env, cwd=cwd, capture_output=capture, text=True, encoding="utf-8")
    except OSError as error:
        return subprocess.CompletedProcess(cmd, 127, "", str(error))


def environment(base: Mapping[str, str], binary: str, expect: str, core: str) -> dict[str, str]:
    """The child environment for one binding run."""
    env = {**base, "OCX_SDK_TEST_BINARY": binary, "OCX_SDK_TEST_EXPECT": expect, "OCX_SDK_TEST_CORE": core}
    if expect == "accept":
        env["PATH"] = os.pathsep.join(p for p in (str(Path(binary).parent), base.get("PATH", "")) if p)
        env["OCX_BINARY_PIN"] = binary
    return env


def main(argv: list[str], root: Path = ROOT, env: Mapping[str, str] = os.environ, runner: Runner = run) -> int:
    """Run the test tasks for each binding; the exit code."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--registry-free", action="store_true")
    parser.add_argument("--task", default="task")
    args = parser.parse_args(argv)
    rows = binding_plan.plan(root)
    if not rows:
        print("run_bindings: no ocx.sh/ocx/cli binding in [group.test.tools] of ocx.toml", file=sys.stderr)
        return 1
    core = binding_plan.tested_core(root)
    (root / "target" / "reports" / "junit").mkdir(parents=True, exist_ok=True)
    status = 0
    for binding, expect in rows:
        done = runner([args.task, "test:binary", f"BINDING={binding}"], capture=True, cwd=root)
        lines = [line.strip() for line in done.stdout.splitlines() if line.strip()]
        binary = lines[-1] if lines else ""
        if done.returncode or not binary:
            print(
                f"run_bindings: `task test:binary BINDING={binding}` printed no binary: {done.stderr.strip()}",
                file=sys.stderr,
            )
            status = 1
            continue
        print(f"== run_bindings: binding={binding} expect={expect} binary={binary}", flush=True)
        cmd = [
            "uv",
            "run",
            "pytest",
            "tests/integration",
            "--junitxml",
            f"target/reports/junit/integration-{binding}.xml",
        ]
        if args.registry_free:
            cmd += ["-m", "not registry"]
        code = runner(cmd, env=environment(env, binary, expect, core), cwd=root).returncode
        if code:
            print(
                f"run_bindings: {binding} exited {code}" + (" (no tests selected)" if code == 5 else ""),
                file=sys.stderr,
            )
            status = 1
    return status


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
