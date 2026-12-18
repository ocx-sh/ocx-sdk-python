"""The bootstrap error tree and the URL helpers that keep credentials out of every message."""

from __future__ import annotations

import os
from collections.abc import Sequence
from pathlib import Path
from typing import Self


def display_url(url: str) -> str:
    """Return `url` as it may appear in an error, a log or `source.json`: no userinfo, query or fragment."""
    scheme, separator, rest = url.partition("://")
    if not separator:
        scheme, rest = "", url
    rest = rest.split("?", 1)[0].split("#", 1)[0]
    slash = rest.find("/")
    authority, path = (rest, "") if slash < 0 else (rest[:slash], rest[slash:])
    host = authority.rsplit("@", 1)[-1]
    return f"{scheme}{separator}{host}{path}"


def has_userinfo(url: str) -> bool:
    """Return whether the authority of `url` carries userinfo (`user:password@host`)."""
    rest = url.partition("://")[2] or url
    authority = rest.split("/", 1)[0].split("?", 1)[0].split("#", 1)[0]
    return "@" in authority


def require_https(url: str) -> None:
    """Raise `InsecureUrlError` unless `url` is an https URL without a user name or password."""
    if url[:8].lower() != "https://":
        raise InsecureUrlError.not_https(url)
    if has_userinfo(url):
        raise InsecureUrlError.credentials(url)


def _rebuild(cls: type[BootstrapError], args: tuple[object, ...], attributes: dict[str, object]) -> BootstrapError:
    error = cls.__new__(cls, *args)
    error.__dict__.update(attributes)
    return error


class BootstrapError(Exception):
    """Base of every error raised while bootstrap looks for or installs an `ocx` binary; it pickles.

    Provision is a separate surface from the session client: this is not an `OcxError`.
    """

    def __reduce__(self) -> tuple[object, ...]:
        # Constructors take more than the message, so the default `cls(*args)` rebuild fails; skip `__init__`.
        return _rebuild, (type(self), self.args, self.__dict__)


class NoCandidateError(BootstrapError):
    """No acceptable binary exists.

    Attributes:
        rejected: Each rejected candidate with the reason it was rejected.
    """

    def __init__(self, rejected: Sequence[tuple[Path, str]] = ()) -> None:
        self.rejected = tuple(rejected)
        if not self.rejected:
            super().__init__(
                "no ocx binary was found through OCX_BINARY_PIN, PATH or the bootstrap cache; install ocx, or call "
                "`bootstrap.ensure` to download one"
            )
            return
        listing = "; ".join(f"`{path}`: {reason}" for path, reason in self.rejected)
        super().__init__(
            f"no usable ocx binary was found; rejected: {listing}; install a fitting ocx, or call "
            "`bootstrap.ensure` to download one"
        )


class PinRejectedError(BootstrapError):
    """`OCX_BINARY_PIN` names a binary that cannot be used.

    Attributes:
        path: The pinned path.
        reason: Why the pin was rejected.
    """

    def __init__(self, path: Path, reason: str) -> None:
        self.path = path
        self.reason = reason
        super().__init__(
            f"OCX_BINARY_PIN names `{path}`, which cannot be used: {reason}; fix the path or unset OCX_BINARY_PIN"
        )


class IncompatibleError(BootstrapError):
    """A binary was found but its handshake failed or its contract differs; `__cause__` holds the `OcxError`.

    Attributes:
        path: The binary.
        reason: Why it cannot be used.
    """

    def __init__(self, path: Path, reason: str) -> None:
        self.path = path
        self.reason = reason
        super().__init__(f"`{path}` cannot be used: {reason}; install an ocx release this SDK supports")


class InsecureUrlError(BootstrapError):
    """A URL is not https, or carries a user name or password.

    Attributes:
        url: The URL without userinfo, query or fragment.
    """

    def __init__(self, message: str, *, url: str) -> None:
        self.url = url
        super().__init__(message)

    @classmethod
    def not_https(cls, url: str) -> Self:
        """Build the error for a URL that does not use https."""
        shown = display_url(url)
        return cls(
            f"`{shown}` is not an https URL; bootstrap downloads over https only, so use an https URL", url=shown
        )

    @classmethod
    def credentials(cls, url: str) -> Self:
        """Build the error for a URL with userinfo; the message never repeats it."""
        shown = display_url(url)
        return cls(
            f"`{shown}` carries a user name or password; bootstrap does not send credentials in a URL, so remove "
            "them from the URL",
            url=shown,
        )


class CaBundleError(BootstrapError):
    """The CA bundle cannot be read or holds no certificate.

    Attributes:
        path: The bundle path.
        reason: Why it cannot be used.
    """

    def __init__(self, path: str | os.PathLike[str], reason: str) -> None:
        self.path = os.fspath(path)
        self.reason = reason
        super().__init__(
            f"the CA bundle `{self.path}` cannot be used: {reason}; fix the file named by `Options.ca_bundle` or "
            "OCX_INSTALL_CA_BUNDLE"
        )


class DownloadError(BootstrapError):
    """A transport, proxy or HTTP status failure.

    Attributes:
        url: The URL without userinfo, query or fragment, or empty for a proxy fault.
        status: The HTTP status, or `None` when no response arrived.
        variable: The proxy variable at fault, or `None`.
        transient: Whether another attempt can succeed: a transport fault, 408, 429 or 5xx.
    """

    def __init__(
        self,
        message: str,
        *,
        url: str = "",
        status: int | None = None,
        variable: str | None = None,
        transient: bool = False,
    ) -> None:
        self.url = url
        self.status = status
        self.variable = variable
        self.transient = transient
        super().__init__(message)

    @classmethod
    def network(cls, url: str, reason: str, *, transient: bool = True) -> Self:
        """Build the error for a connection that failed."""
        shown = display_url(url)
        return cls(
            f"cannot reach `{shown}`: {reason}; check the network, the HTTPS_PROXY and NO_PROXY variables and the "
            "CA bundle (`Options.ca_bundle`)",
            url=shown,
            transient=transient,
        )

    @classmethod
    def http(cls, url: str, status: int) -> Self:
        """Build the error for an error status; 408, 429 and 5xx are transient."""
        shown = display_url(url)
        return cls(
            f"`{shown}` answered with HTTP status {status}; check the URL (`Options.dist_url` or `Options.mirror_url`)",
            url=shown,
            status=status,
            transient=status in (408, 429) or status >= 500,
        )

    @classmethod
    def proxy(cls, variable: str, reason: str) -> Self:
        """Build the error for a proxy variable that holds an unusable value."""
        return cls(
            f"{variable} is not a usable proxy: {reason}; fix or unset {variable}",
            variable=variable,
        )


class ManifestError(BootstrapError):
    """The manifest is unusable, has no row for the version and target, or the platform has no release."""

    @classmethod
    def invalid(cls, url: str, reason: str) -> Self:
        """Build the error for a manifest that is not the document the installer reads."""
        return cls(
            f"the manifest at `{display_url(url)}` is not usable: {reason}; check the dist URL (`Options.dist_url`)"
        )

    @classmethod
    def no_release(cls, version: str, target: str) -> Self:
        """Build the error for a manifest without a row for `version` and `target`."""
        return cls(
            f"the manifest has no release `{version}` for `{target}`; name another version (`Options.version`) or a "
            "channel (`Options.channel`)"
        )

    @classmethod
    def unsupported_platform(cls, system: str, machine: str) -> Self:
        """Build the error for a host that has no release archive."""
        return cls(
            f"no ocx release exists for {system} on {machine}; install ocx yourself and set OCX_BINARY_PIN to it"
        )


class ChecksumMismatchError(BootstrapError):
    """A download does not hash to the expected digest; nothing was installed.

    Attributes:
        url: The URL without userinfo, query or fragment.
        expected: The expected sha256.
        found: The sha256 of the bytes received.
    """

    def __init__(self, url: str, expected: str, found: str) -> None:
        self.url = display_url(url)
        self.expected = expected
        self.found = found
        super().__init__(
            f"the download from `{self.url}` hashes to {found}, expected {expected}; nothing was installed, so retry "
            "or check the mirror (`Options.mirror_url`)"
        )


class ArchiveError(BootstrapError):
    """The archive format is unsupported, its member is missing or ambiguous, or a size cap was reached.

    Attributes:
        limit: The byte cap that was reached, or `None`.
    """

    def __init__(self, message: str, *, limit: int | None = None) -> None:
        self.limit = limit
        super().__init__(message)

    @classmethod
    def invalid(cls, reason: str) -> Self:
        """Build the error for an archive that does not hold exactly one `ocx` file."""
        return cls(f"the release archive is not usable: {reason}; check the download source")

    @classmethod
    def unsupported_format(cls, filename: str) -> Self:
        """Build the error for an archive that is neither `.tar.gz` nor `.zip`."""
        return cls(
            f"the release archive `{filename}` is neither .tar.gz nor .zip; check the dist URL (`Options.dist_url`)"
        )

    @classmethod
    def too_large(cls, what: str, limit: int) -> Self:
        """Build the error for a download or an archive entry past its size cap."""
        return cls(
            f"{what} is larger than the limit of {limit} bytes and was not used; check that the URL names an ocx "
            "release",
            limit=limit,
        )


class CacheError(BootstrapError):
    """The cache root or an install step is unusable.

    Attributes:
        path: The path at fault, or `None`.
    """

    def __init__(self, message: str, *, path: Path | None = None) -> None:
        self.path = path
        super().__init__(message)

    @classmethod
    def unusable(cls, path: Path, reason: str) -> Self:
        """Build the error for a cache path that fails a check."""
        return cls(
            f"the bootstrap cache at `{path}` cannot be used: {reason}; fix it, or name another directory with "
            "`Options.cache_dir`",
            path=path,
        )

    @classmethod
    def io(cls, path: Path, error: OSError) -> Self:
        """Build the error for a file operation that failed."""
        return cls(
            f"cannot access `{path}`: {error}; check that the path exists and that you may write there", path=path
        )
