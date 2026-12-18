"""A package is built, pushed to the local registry and pulled back through the generated client."""

from pathlib import Path

import pytest

from ocx_sdk import Ocx, PackageCreateArgs, PackagePullArgs, PackagePushArgs, Success, env
from ocx_sdk.session import Session

pytestmark = pytest.mark.registry


def test_package_round_trips_through_the_registry(accepted: None, binary: Path, registry: str, tmp_path: Path) -> None:
    home = tmp_path / "ocx-home"
    home.mkdir()
    ocx = Session().var(env.OCX_HOME, str(home)).var(env.OCX_INSECURE_REGISTRIES, registry).apply(Ocx(binary))

    content = tmp_path / "content"
    (content / "share").mkdir(parents=True)
    (content / "share" / "hello.txt").write_text("hello from the sdk\n")
    metadata = tmp_path / "metadata.json"
    metadata.write_text('{"type":"bundle","version":1}')

    identifier = f"{registry}/sdk-roundtrip:1.0.0"
    bundle = tmp_path / "bundle.tar.gz"
    ocx.package_create(
        PackageCreateArgs(content, identifier=identifier, platform="any", output=bundle, metadata=metadata)
    )

    pushed = ocx.package_push(
        PackagePushArgs(
            identifier=identifier,
            platform="any",
            metadata=tmp_path / "bundle-metadata.json",
            layers=[str(bundle)],
        )
    )
    assert isinstance(pushed, Success), pushed

    # `package_create` also wrote `bundle-metadata.json` beside the bundle, which the push above reads.
    assert (tmp_path / "bundle-metadata.json").is_file()

    # A second client with an empty OCX_HOME has nothing local, so the content can only come from the registry.
    fresh = tmp_path / "fresh-home"
    fresh.mkdir()
    puller = Session().var(env.OCX_HOME, str(fresh)).var(env.OCX_INSECURE_REGISTRIES, registry).apply(Ocx(binary))
    pulled = puller.package_pull(PackagePullArgs([identifier], platform="any"))
    assert len(pulled.items) == 1
    root = Path(pulled.items[0].path)
    assert fresh in root.parents, root
    assert (root / "content" / "share" / "hello.txt").read_text() == "hello from the sdk\n"
