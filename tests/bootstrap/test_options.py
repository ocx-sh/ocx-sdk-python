"""Option resolution, the target table and the error tree of the provision internals."""

from __future__ import annotations

import os
from collections.abc import Iterator, Mapping
from pathlib import Path

import pytest

from ocx_sdk._provision import errors
from ocx_sdk._provision.errors import (
    ArchiveError,
    BootstrapError,
    CaBundleError,
    CacheError,
    ChecksumMismatchError,
    DownloadError,
    IncompatibleError,
    InsecureUrlError,
    ManifestError,
    NoCandidateError,
    PinRejectedError,
    display_url,
    has_userinfo,
    require_https,
)
from ocx_sdk._provision.options import DEFAULT_DIST_URL, Channel, Options
from ocx_sdk._provision.target import RELEASE_TARGETS, canonical, host, target_for

IGNORED_KNOBS = (
    "OCX_INSTALL_QUIET",
    "OCX_INSTALL_PRINT_PATH",
    "OCX_INSTALL_NO_SMOKETEST",
    "OCX_INSTALL_DOWNLOADER",
    "OCX_INSTALL_REPO",
    "OCX_INSTALL_NO_SETUP",
    "OCX_NO_MODIFY_PATH",
)


def resolve(environment: dict[str, str], **fields: object):
    return Options(environment=environment, **fields).resolve()  # type: ignore[arg-type]


def test_every_value_defaults_when_nothing_is_set():
    resolved = resolve({})
    assert resolved.dist_url == DEFAULT_DIST_URL == "https://setup.ocx.sh/dist.json"
    assert (resolved.version, resolved.mirror_url, resolved.ca_bundle) == (None, None, None)
    assert (resolved.channel, resolved.min_version, resolved.cache_dir, resolved.force) == (None, None, None, False)


def test_variable_beats_the_default():
    resolved = resolve(
        {
            "OCX_INSTALL_VERSION": "0.7.1",
            "OCX_INSTALL_DIST_URL": "https://dist.example/d.json",
            "OCX_INSTALL_MIRROR_URL": "https://mirror.example",
            "OCX_INSTALL_CA_BUNDLE": "/etc/ca.pem",
            "OCX_INSTALL_FORCE": "1",
        }
    )
    assert resolved.version == "0.7.1"
    assert resolved.dist_url == "https://dist.example/d.json"
    assert resolved.mirror_url == "https://mirror.example"
    assert resolved.ca_bundle == "/etc/ca.pem"
    assert resolved.force is True


def test_an_explicit_empty_string_counts_as_unset(tmp_path: Path):
    variables = {
        "OCX_INSTALL_VERSION": "0.7.1",
        "OCX_INSTALL_MIRROR_URL": "https://mirror.example",
        "OCX_INSTALL_CA_BUNDLE": "/etc/ca.pem",
    }
    resolved = Options(version="", mirror_url="", ca_bundle="", dist_url="", environment=variables).resolve()
    assert (resolved.version, resolved.mirror_url, resolved.ca_bundle) == (
        "0.7.1",
        "https://mirror.example",
        "/etc/ca.pem",
    )
    assert resolved.dist_url == DEFAULT_DIST_URL
    bare = Options(version="", mirror_url="", ca_bundle="", environment={}).resolve()
    assert (bare.version, bare.mirror_url, bare.ca_bundle) == (None, None, None)


def test_explicit_field_beats_the_variable(tmp_path: Path):
    resolved = resolve(
        {
            "OCX_INSTALL_VERSION": "0.7.1",
            "OCX_INSTALL_DIST_URL": "https://env.example/d.json",
            "OCX_INSTALL_MIRROR_URL": "https://env.example",
            "OCX_INSTALL_CA_BUNDLE": "/env.pem",
        },
        version="0.8.0",
        dist_url="https://set.example/d.json",
        mirror_url="https://set.example",
        ca_bundle=tmp_path / "set.pem",
        channel=Channel.NEXT,
        min_version="0.7.0",
        cache_dir=str(tmp_path),
        force=True,
    )
    assert resolved.version == "0.8.0"
    assert resolved.dist_url == "https://set.example/d.json"
    assert resolved.mirror_url == "https://set.example"
    assert resolved.ca_bundle == str(tmp_path / "set.pem")
    assert (resolved.channel, resolved.min_version, resolved.cache_dir) == (Channel.NEXT, "0.7.0", tmp_path)
    assert resolved.force is True


def test_empty_variable_is_unset():
    resolved = resolve(
        {
            "OCX_INSTALL_VERSION": "",
            "OCX_INSTALL_DIST_URL": "",
            "OCX_INSTALL_MIRROR_URL": "",
            "OCX_INSTALL_CA_BUNDLE": "",
            "OCX_INSTALL_FORCE": "",
        }
    )
    assert resolved.dist_url == DEFAULT_DIST_URL
    assert (resolved.version, resolved.mirror_url, resolved.ca_bundle, resolved.force) == (None, None, None, False)


def test_force_truthy_set_is_exact():
    for truthy in ("1", "true", "yes", "TRUE", "YES", "True", "Yes"):
        assert resolve({"OCX_INSTALL_FORCE": truthy}).force, truthy
    for falsy in ("0", "false", "no", "", "on", "tRuE", " 1"):
        assert not resolve({"OCX_INSTALL_FORCE": falsy}).force, falsy


class Duplicating(Mapping[str, str]):
    """A mapping whose items repeat a name, like an environment block built by appending."""

    def __init__(self, pairs: list[tuple[str, str]]) -> None:
        self.pairs = pairs

    def __getitem__(self, key: str) -> str:
        return next(value for name, value in reversed(self.pairs) if name == key)

    def __iter__(self) -> Iterator[str]:
        return (name for name, _ in self.pairs)

    def __len__(self) -> int:
        return len(self.pairs)

    def items(self):  # type: ignore[override]
        return iter(self.pairs)


def test_last_snapshot_entry_wins():
    snapshot = Duplicating([("OCX_INSTALL_VERSION", "0.3.0"), ("OCX_INSTALL_VERSION", "0.7.0")])
    resolved = Options(environment=snapshot).resolve()
    assert resolved.version == "0.7.0"
    assert resolved.environment == {"OCX_INSTALL_VERSION": "0.7.0"}


def test_snapshot_replaces_the_process_environment(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("OCX_INSTALL_VERSION", "9.9.9")
    assert resolve({}).version is None
    assert "PATH" not in resolve({}).environment


def test_none_environment_snapshots_os_environ_once(monkeypatch: pytest.MonkeyPatch):
    class Counting(dict[str, str]):
        reads = 0

        def items(self):  # type: ignore[override]
            Counting.reads += 1
            return super().items()

    live = Counting({"OCX_INSTALL_VERSION": "0.7.2", "OCX_INSTALL_FORCE": "yes"})
    monkeypatch.setattr(os, "environ", live)
    resolved = Options().resolve()
    assert Counting.reads == 1
    assert (resolved.version, resolved.force) == ("0.7.2", True)
    live["OCX_INSTALL_VERSION"] = "changed"
    assert resolved.environment["OCX_INSTALL_VERSION"] == "0.7.2"


def test_ignored_knobs_change_nothing():
    plain = resolve({})
    noisy = resolve(dict.fromkeys(IGNORED_KNOBS, "1"))
    for field in ("version", "dist_url", "mirror_url", "ca_bundle", "force", "channel", "min_version", "cache_dir"):
        assert getattr(noisy, field) == getattr(plain, field), field


def test_repr_lists_variable_names_only():
    options = Options(
        dist_url="https://user:hunter2@dist.example/d.json?sig=abc",
        environment={"HTTPS_PROXY": "http://u:s3cret@proxy:3128"},
    )
    for text in (repr(options), repr(options.resolve())):
        assert "HTTPS_PROXY" in text and "<redacted>" in text
        assert "s3cret" not in text and "hunter2" not in text and "sig=abc" not in text
        assert "https://dist.example/d.json" in text
    assert "environment=None" in repr(Options())
    assert "mirror_url=None" in repr(Options())


def test_target_table_matches_the_release_targets():
    assert sorted(RELEASE_TARGETS.values()) == [
        "aarch64-apple-darwin",
        "aarch64-pc-windows-msvc",
        "aarch64-unknown-linux-gnu",
        "x86_64-apple-darwin",
        "x86_64-pc-windows-msvc",
        "x86_64-unknown-linux-gnu",
    ]
    assert target_for("Linux", "x86_64") == "x86_64-unknown-linux-gnu"
    assert target_for("Linux", "aarch64") == "aarch64-unknown-linux-gnu"
    assert target_for("Darwin", "arm64") == "aarch64-apple-darwin"
    assert target_for("Darwin", "x86_64") == "x86_64-apple-darwin"
    assert target_for("Windows", "AMD64") == "x86_64-pc-windows-msvc"
    assert target_for("Windows", "ARM64") == "aarch64-pc-windows-msvc"
    assert host() in RELEASE_TARGETS.values()


def test_unsupported_platform_is_a_manifest_error():
    for system, machine in (("FreeBSD", "x86_64"), ("Linux", "riscv64"), ("Windows", "x86")):
        with pytest.raises(ManifestError, match=f"{system} on {machine}.*OCX_BINARY_PIN"):
            target_for(system, machine)


def test_msvc_stands_in_for_gnullvm():
    assert canonical("x86_64-pc-windows-gnullvm") == "x86_64-pc-windows-msvc"
    assert canonical("aarch64-pc-windows-gnullvm") == "aarch64-pc-windows-msvc"
    assert canonical("x86_64-pc-windows-msvc") == "x86_64-pc-windows-msvc"
    assert canonical("x86_64-unknown-linux-gnu") == "x86_64-unknown-linux-gnu"


def test_display_url_drops_userinfo_query_and_fragment():
    assert display_url("https://user:pw@host:8443/a/b?sig=1#frag") == "https://host:8443/a/b"
    assert display_url("https://host") == "https://host"
    assert display_url("host/path?x") == "host/path"
    assert has_userinfo("https://user:pw@host/x")
    assert not has_userinfo("https://host/x@y")
    assert not has_userinfo("host/x")


def test_require_https_refuses_http_and_credentials_without_echoing_them():
    require_https("HTTPS://dl.example/x")
    with pytest.raises(InsecureUrlError, match="not an https URL") as plain:
        require_https("http://dl.example/x")
    assert plain.value.url == "http://dl.example/x"
    with pytest.raises(InsecureUrlError) as secret:
        require_https("https://user:hunter2@dl.example/x?sig=abc")
    assert secret.value.url == "https://dl.example/x"
    assert "hunter2" not in str(secret.value) and "sig=abc" not in str(secret.value)


def test_every_error_is_a_bootstrap_error_that_names_its_subject_and_a_next_step():
    cases = [
        (NoCandidateError(), "OCX_BINARY_PIN, PATH or the bootstrap cache", "bootstrap.ensure"),
        (
            NoCandidateError([(Path("/a/ocx"), "too old"), (Path("/b/ocx"), "no handshake")]),
            str(Path("/a/ocx")),
            "bootstrap.ensure",
        ),
        (PinRejectedError(Path("/p/ocx.bat"), "a batch file"), str(Path("/p/ocx.bat")), "unset OCX_BINARY_PIN"),
        (IncompatibleError(Path("/x/ocx"), "contract differs"), str(Path("/x/ocx")), "install an ocx release"),
        (CaBundleError("/ca.pem", "no certificate"), "/ca.pem", "OCX_INSTALL_CA_BUNDLE"),
        (DownloadError.network("https://u:p@h.example/x?q=1", "reset"), "https://h.example/x", "check the network"),
        (DownloadError.http("https://h.example/x", 404), "HTTP status 404", "Options.dist_url"),
        (DownloadError.proxy("https_proxy", "socks is not supported"), "https_proxy", "fix or unset"),
        (
            ManifestError.invalid("https://h.example/d.json?k=v", "schema 2"),
            "https://h.example/d.json",
            "Options.dist_url",
        ),
        (ManifestError.no_release("0.9.0", "x86_64-unknown-linux-gnu"), "`0.9.0`", "Options.version"),
        (
            ChecksumMismatchError("https://h.example/a?x=1", "a" * 64, "b" * 64),
            "https://h.example/a",
            "Options.mirror_url",
        ),
        (ArchiveError.invalid("two ocx members"), "two ocx members", "download source"),
        (ArchiveError.unsupported_format("ocx.rar"), "ocx.rar", "Options.dist_url"),
        (ArchiveError.too_large("the manifest", 8), "limit of 8 bytes", "names an ocx release"),
        (CacheError.unusable(Path("/c"), "a symlink"), str(Path("/c")), "Options.cache_dir"),
        (CacheError.io(Path("/c/x"), PermissionError("denied")), "denied", "you may write there"),
    ]
    for error, subject, step in cases:
        assert isinstance(error, BootstrapError)
        assert subject in str(error) and step in str(error), error


def test_download_error_marks_the_transient_statuses():
    transient = [DownloadError.http("https://h.example", status).transient for status in (408, 429, 500, 503, 599)]
    permanent = [DownloadError.http("https://h.example", status).transient for status in (400, 401, 404, 410)]
    assert all(transient) and not any(permanent)
    assert DownloadError.network("https://h.example", "reset").transient
    assert not DownloadError.network("https://h.example", "bad redirect", transient=False).transient
    assert not DownloadError.proxy("ALL_PROXY", "bad").transient


def test_error_attributes_carry_the_structured_fields():
    assert ArchiveError.too_large("the archive", 5).limit == 5
    assert CacheError.unusable(Path("/c"), "x").path == Path("/c")
    assert ChecksumMismatchError("https://h.example/a", "e", "f").found == "f"
    assert DownloadError.http("https://h.example/a", 503).status == 503
    assert DownloadError.proxy("NO_PROXY", "bad").variable == "NO_PROXY"
    assert errors.NoCandidateError([(Path("/a"), "r")]).rejected == ((Path("/a"), "r"),)
