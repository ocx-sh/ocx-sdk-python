"""The root surface: its names, and one public path for each public class or function."""

import importlib
import inspect
import pickle
from collections import defaultdict
from importlib.metadata import PackageNotFoundError
from pathlib import Path

import pytest

import ocx_sdk
from ocx_sdk import _generated
from ocx_sdk._generated.runtime import OcxError
from ocx_sdk._provision import errors as provision_errors
from ocx_sdk.bootstrap import CacheError, ChecksumMismatchError
from ocx_sdk.envmodel import ComposeError

HAND_MODULES = ["bootstrap", "contract", "env", "envmodel", "retry", "session", "types"]
PUBLIC_MODULES = ["ocx_sdk", *(f"ocx_sdk.{name}" for name in HAND_MODULES)]


def public_names(module_name: str) -> list[str]:
    """`__all__`, or for a module without one the public classes and functions it defines itself."""
    module = importlib.import_module(module_name)
    declared = getattr(module, "__all__", None)
    if declared is not None:
        return list(declared)
    return [
        name
        for name, value in vars(module).items()
        if not name.startswith("_")
        and (inspect.isclass(value) or inspect.isfunction(value))
        and value.__module__ == module_name
    ]


def test_root_all_lists_the_modules_then_the_generated_names() -> None:
    assert ocx_sdk.__all__ == ["__version__", *HAND_MODULES, *_generated.__all__]


def test_every_root_name_resolves() -> None:
    for name in ocx_sdk.__all__:
        assert hasattr(ocx_sdk, name), name


def test_generated_names_are_disjoint_from_hand_module_names() -> None:
    assert not set(_generated.__all__) & {"__version__", *HAND_MODULES}


def test_version_comes_from_the_installed_distribution() -> None:
    from importlib.metadata import version

    assert ocx_sdk.__version__ == version("ocx-sdk")


def test_each_public_class_or_function_has_one_public_path() -> None:
    """Counts the (module, name) pairs per object identity over the `__all__` of every public module.

    Only classes and functions count: a module is not an object with a path of its own, and an equal string or integer
    constant is not the same object in any sense that matters to a caller.
    """
    paths: defaultdict[int, set[tuple[str, str]]] = defaultdict(set)
    qualnames: dict[int, str] = {}
    for module_name in PUBLIC_MODULES:
        module = importlib.import_module(module_name)
        for name in public_names(module_name):
            value = getattr(module, name)
            if inspect.isclass(value) or inspect.isfunction(value):
                paths[id(value)].add((module_name, name))
                qualnames[id(value)] = value.__qualname__
    extra = {qualnames[key]: sorted(pairs) for key, pairs in paths.items() if len(pairs) > 1}
    assert extra == {}


@pytest.mark.parametrize("module_name", PUBLIC_MODULES)
def test_every_declared_public_name_resolves(module_name: str) -> None:
    module = importlib.import_module(module_name)
    assert all(hasattr(module, name) for name in public_names(module_name))


def test_import_without_the_distribution_names_the_next_step(monkeypatch: pytest.MonkeyPatch) -> None:
    def missing(_name: str) -> str:
        raise PackageNotFoundError

    monkeypatch.setattr("importlib.metadata.version", missing)
    try:
        with pytest.raises(ImportError, match="uv sync"):
            importlib.reload(ocx_sdk)
    finally:
        monkeypatch.undo()
        importlib.reload(ocx_sdk)


@pytest.mark.parametrize("name", ["types", "env", "contract"])
def test_each_facade_all_equals_its_generated_module(name: str) -> None:
    facade = importlib.import_module(f"ocx_sdk.{name}")
    generated = importlib.import_module(f"ocx_sdk._generated.{name}")
    assert facade.__all__ == generated.__all__


@pytest.mark.parametrize(
    "error",
    [
        ChecksumMismatchError("https://example.test/ocx.tar.xz", "aa", "bb"),
        CacheError.unusable(Path("/cache"), "it is read-only"),
    ],
    ids=["positional", "keyword-only"],
)
def test_hand_layer_error_survives_pickle(error: Exception) -> None:
    """An error crosses a process boundary: the copy has the same type, message and attributes."""
    copy = pickle.loads(pickle.dumps(error))
    assert type(copy) is type(error)
    assert str(copy) == str(error)
    assert copy.__dict__ == error.__dict__


def _bootstrap_error_classes() -> list[type[provision_errors.BootstrapError]]:
    found: list[type[provision_errors.BootstrapError]] = []
    todo = [provision_errors.BootstrapError]
    while todo:
        cls = todo.pop()
        found.append(cls)
        todo.extend(cls.__subclasses__())
    return found


_SAMPLES: dict[str, object] = {
    "message": "boom",
    "rejected": [(Path("/a"), "no")],
    "path": Path("/p"),
    "reason": "why",
    "url": "https://example.test/x",
    "expected": "aa",
    "found": "bb",
    "limit": 7,
    "status": 503,
    "variable": "HTTPS_PROXY",
    "transient": True,
}


def _sample(cls: type[Exception]) -> Exception:
    """Build `cls` from its signature; a parameter without a sample fails by name."""
    args: list[object] = []
    kwargs: dict[str, object] = {}
    try:
        parameters = inspect.signature(cls).parameters
    except ValueError:  # inherits the builtin constructor, which takes a message
        return cls("boom")
    for name, param in parameters.items():
        if param.kind is param.VAR_POSITIONAL:
            args.append("boom")
            continue
        assert name in _SAMPLES, f"{cls.__name__} parameter `{name}` has no sample in _SAMPLES"
        if param.kind is param.KEYWORD_ONLY:
            kwargs[name] = _SAMPLES[name]
        else:
            args.append(_SAMPLES[name])
    return cls(*args, **kwargs)


def test_bootstrap_error_is_not_an_ocx_error() -> None:
    """Provision and the session client are two surfaces: `except OcxError` must not catch a provision error."""
    assert not issubclass(provision_errors.BootstrapError, OcxError)
    assert not any(issubclass(cls, OcxError) for cls in _bootstrap_error_classes())


@pytest.mark.parametrize("cls", _bootstrap_error_classes(), ids=lambda cls: cls.__name__)
def test_every_bootstrap_error_survives_pickle(cls: type[Exception]) -> None:
    """The copy has the same type, message and attributes."""
    error = _sample(cls)
    copy = pickle.loads(pickle.dumps(error))
    assert type(copy) is cls
    assert str(copy) == str(error)
    assert copy.__dict__ == error.__dict__


def test_compose_error_survives_pickle() -> None:
    copy = pickle.loads(pickle.dumps(ComposeError("bad row")))
    assert type(copy) is ComposeError
    assert str(copy) == "bad row"
