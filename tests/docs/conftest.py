"""Fixtures for `test_examples.py` only. `test_binding.py` needs none of them."""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from seed import seed


@pytest.fixture(scope="session")
def binding_binary() -> Path:
    value = os.environ.get("OCX_SDK_TEST_BINARY")
    if not value:
        pytest.fail("OCX_SDK_TEST_BINARY is unset; run the examples through `task docs:capture-check`")
    path = Path(value)
    if not path.is_file():
        pytest.fail(f"OCX_SDK_TEST_BINARY is not a file: {value}; run the examples through `task docs:capture-check`")
    return path


@pytest.fixture(scope="session")
def example_root(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Session temp root; each example runs in `<root>/<slug>`, OCX_HOME is `<root>/ocx-home`."""
    return tmp_path_factory.mktemp("docs-examples")


@pytest.fixture(scope="session")
def example_env(binding_binary: Path, example_root: Path) -> dict[str, str]:
    env = dict(os.environ)
    env["PATH"] = f"{binding_binary.parent}{os.pathsep}{env.get('PATH', '')}"
    env["OCX_BINARY_PIN"] = str(binding_binary)
    env["OCX_HOME"] = str(example_root / "ocx-home")
    return env  # OCX_SDK_TEST_REGISTRY and OCX_INSECURE_REGISTRIES pass through from the task


@pytest.fixture(scope="session")
def seeded_registry(binding_binary: Path, example_env: dict[str, str]) -> str:
    """Seed `docs/hello:1.0.0` once per session; only requested by `registry` examples."""
    registry = example_env.get("OCX_SDK_TEST_REGISTRY")
    if not registry:
        pytest.fail("OCX_SDK_TEST_REGISTRY is unset; start a registry and export it")
    return seed(registry, str(binding_binary), example_env)


@pytest.fixture(autouse=True)
def _seed_for_registry_examples(request: pytest.FixtureRequest) -> None:
    if request.node.get_closest_marker("registry"):
        request.getfixturevalue("seeded_registry")
