"""The built wheel imports on its own: no source tree, no index, no site customisation.

The build needs the network once, for the build backend; the install into the fresh environment does not.
"""

import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


def test_the_built_wheel_imports_in_a_fresh_environment(tmp_path: Path) -> None:
    if shutil.which("uv") is None:
        pytest.fail(
            "uv builds the wheel and is missing; install it with `ocx exec -- uv --version` or `pip install uv`"
        )
    dist = tmp_path / "dist"
    subprocess.run(["uv", "build", "--wheel", "--out-dir", str(dist)], cwd=ROOT, check=True, capture_output=True)
    (wheel,) = dist.glob("ocx_sdk-*.whl")
    with zipfile.ZipFile(wheel) as archive:
        members = set(archive.namelist())
    assert {"ocx_sdk/_generated/__init__.py", "ocx_sdk/py.typed"} <= members
    venv = tmp_path / "venv"
    subprocess.run(["uv", "venv", "--python", sys.executable, str(venv)], check=True, capture_output=True)
    python = venv / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")
    subprocess.run(
        ["uv", "pip", "install", "--no-index", "--python", str(python), str(wheel)], check=True, capture_output=True
    )
    done = subprocess.run(
        [str(python), "-I", "-c", "import ocx_sdk; from ocx_sdk._generated import Ocx; print(ocx_sdk.__version__)"],
        cwd=tmp_path,
        capture_output=True,
        encoding="utf-8",
    )
    assert done.returncode == 0, done.stderr
    assert done.stdout.strip()
