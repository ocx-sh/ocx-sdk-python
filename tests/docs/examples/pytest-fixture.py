# doc: pytest-fixture
# registry: true
# runner: pytest

# doc-begin
from pathlib import Path

import pytest

from ocx_sdk import Ocx, PackagePullArgs
from ocx_sdk.env import OCX_HOME
from ocx_sdk.session import Session


@pytest.fixture
def ocx(tmp_path: Path) -> Ocx:
    home = tmp_path / "ocx-home"
    home.mkdir()
    return Session().var(OCX_HOME, str(home)).apply(Ocx.discover())


def test_hello_comes_from_the_registry(ocx: Ocx) -> None:
    pulled = ocx.package_pull(PackagePullArgs(["localhost:5000/docs/hello:1.0.0"], platform="any"))
    package_root = Path(pulled.items[0].path)
    assert (package_root / "content" / "bin" / "hello").is_file()


# doc-end
