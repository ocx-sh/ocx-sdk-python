#!/usr/bin/env python3
"""Family checks: the source and dependency rules every ocx SDK shares.

Fails on process spawning (`subprocess`, `os.system`, `os.exec*`, `os.spawn*`, `os.popen`) or a `.message`
read outside `src/ocx_sdk/_generated/`, an import in `src/ocx_sdk` that is neither standard library nor
`ocx_sdk`, a non-empty `[project] dependencies` or any optional dependency, `self setup` or a PATH or
profile write in `bootstrap.py` or `_provision/`, a facade holding more than its re-export, and a public
function or class in a carve-out module beyond `envmodel.compose`, `envmodel.ComposeError`,
`session.registry_slug` and `session.Session`.
Exits 1 with one `path:line: reason` per finding.
"""

from __future__ import annotations

import ast
import re
import sys
import tomllib
from itertools import pairwise
from pathlib import Path

PACKAGE = "src/ocx_sdk/"
GENERATED = PACKAGE + "_generated/"
FACADES = ("types", "env", "contract")
CARVE_OUTS = {"envmodel": {"compose", "ComposeError"}, "session": {"registry_slug", "Session"}}
PROCESS_OS = re.compile(r"system|popen|exec\w*|spawn\w*")
PROFILE = re.compile(
    r"(?:^|[/\\])\.(?:bashrc|zshrc|profile|bash_profile|zprofile)$|(?:^|[/\\])config\.fish$|^setx(?:\s|$)|^(?:ocx\s+)?self\s+setup(?:\s|$)"
)
PROCESS_WHY = "outside src/ocx_sdk/_generated/ (process spawning is generated)"


def _is_provision(rel: str) -> bool:
    return rel == PACKAGE + "bootstrap.py" or rel.startswith(PACKAGE + "_provision/")


def _str(node: ast.AST | None) -> str | None:
    return node.value if isinstance(node, ast.Constant) and isinstance(node.value, str) else None


def _is_path_key(node: ast.AST | None) -> bool:
    return (_str(node) or "").upper() == "PATH"


def _docstrings(tree: ast.Module) -> set[int]:
    ids = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            first = node.body[0] if node.body else None
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant):
                ids.add(id(first.value))
    return ids


class Aliases:
    """Local names bound to the `os` module, to `os.environ` and to `os.putenv`."""

    def __init__(self, tree: ast.Module) -> None:
        self.os, self.environ, self.putenv = set(), set(), set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                # `import os.path` binds `os`; `import os.path as p` binds only `p`, which is not os.
                self.os |= {
                    a.asname or "os" for a in node.names if a.name == "os" or (a.name == "os.path" and not a.asname)
                }
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module == "os":
                self.environ |= {a.asname or a.name for a in node.names if a.name == "environ"}
                self.putenv |= {a.asname or a.name for a in node.names if a.name == "putenv"}

    def is_environ(self, node: ast.AST) -> bool:
        """Whether the node reads os.environ."""
        if isinstance(node, ast.Name):
            return node.id in self.environ
        return (
            isinstance(node, ast.Attribute)
            and node.attr == "environ"
            and isinstance(node.value, ast.Name)
            and node.value.id in self.os
        )


def _process_finding(node: ast.AST, aliases: Aliases) -> str | None:
    if isinstance(node, ast.Import) and any(a.name.split(".")[0] == "subprocess" for a in node.names):
        return f"subprocess {PROCESS_WHY}"
    if isinstance(node, ast.ImportFrom) and node.level == 0:
        if (node.module or "").split(".")[0] == "subprocess":
            return f"subprocess {PROCESS_WHY}"
        if node.module == "os" and any(a.name == "*" or PROCESS_OS.fullmatch(a.name) for a in node.names):
            return f"os process call {PROCESS_WHY}"
    if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id in aliases.os:
        if PROCESS_OS.fullmatch(node.attr):
            return f"os.{node.attr} process call {PROCESS_WHY}"
    if isinstance(node, ast.Call):
        func = node.func
        name = func.id if isinstance(func, ast.Name) else func.attr if isinstance(func, ast.Attribute) else ""
        if (
            name in ("import_module", "__import__")
            and (_str(node.args[0] if node.args else None) or "").split(".")[0] == "subprocess"
        ):
            return f"subprocess {PROCESS_WHY}"
    return None


def _message_finding(node: ast.AST) -> str | None:
    read = isinstance(node, ast.Attribute) and node.attr == "message" and isinstance(node.ctx, ast.Load)
    dynamic = (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "getattr"
        and len(node.args) > 1
        and _str(node.args[1]) == "message"
    )
    return ".message read outside src/ocx_sdk/_generated/" if read or dynamic else None


def _import_finding(node: ast.AST) -> str | None:
    names = []
    if isinstance(node, ast.Import):
        names = [a.name for a in node.names]
    elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
        names = [node.module]
    for name in names:
        top = name.split(".")[0]
        if top != "ocx_sdk" and top not in sys.stdlib_module_names:
            return f"import {top} is neither standard library nor ocx_sdk"
    return None


def _written_keys(call: ast.Call) -> list[ast.AST | None]:
    """The key nodes an `environ.update` or `setdefault` call writes: dict keys, pair heads, the first argument."""
    keys: list[ast.AST | None] = []
    for arg in call.args[:1]:
        if isinstance(arg, ast.Dict):
            keys += arg.keys
        elif isinstance(arg, (ast.List, ast.Tuple, ast.Set)):
            keys += [e.elts[0] for e in arg.elts if isinstance(e, (ast.List, ast.Tuple)) and e.elts]
        else:
            keys.append(arg)
    return keys


def _machine_finding(node: ast.AST, aliases: Aliases, docs: set[int]) -> str | None:
    text = _str(node)
    if text is not None and id(node) not in docs and PROFILE.search(text):
        return "self setup, setx or profile path in the provision code"
    if isinstance(node, (ast.List, ast.Tuple)):
        words = [e.value for e in node.elts if isinstance(e, ast.Constant)]
        if any(a == "self" and b == "setup" for a, b in pairwise(words)):
            return "self setup in the provision code"
    if (
        isinstance(node, ast.Subscript)
        and isinstance(node.ctx, (ast.Store, ast.Del))
        and aliases.is_environ(node.value)
        and _is_path_key(node.slice)
    ):
        return "PATH write to os.environ in the provision code"
    if isinstance(node, ast.AugAssign) and aliases.is_environ(node.target):
        return "PATH write to os.environ in the provision code"
    if isinstance(node, ast.Call):
        func = node.func
        if (
            isinstance(func, ast.Attribute)
            and func.attr == "putenv"
            and isinstance(func.value, ast.Name)
            and func.value.id in aliases.os
        ) or (isinstance(func, ast.Name) and func.id in aliases.putenv):
            if node.args and _is_path_key(node.args[0]):
                return "PATH write to os.environ in the provision code"
        if isinstance(func, ast.Attribute) and func.attr in ("update", "setdefault") and aliases.is_environ(func.value):
            if any(_is_path_key(k) for k in _written_keys(node)) or any(
                (k.arg or "").upper() == "PATH" for k in node.keywords
            ):
                return "PATH write to os.environ in the provision code"
    return None


def _facade_findings(name: str, tree: ast.Module) -> list[tuple[int, str]]:
    """The ADR facade: the module import, the star import, `__all__ = []` and `__all__ += _<name>.__all__`."""
    module = f"ocx_sdk._generated.{name}"
    seen = {"module import": False, "star import": False, "__all__ = []": False, "__all__ extension": False}
    problems = []
    for i, stmt in enumerate(tree.body):
        if i == 0 and isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Constant):
            continue
        if (
            isinstance(stmt, ast.ImportFrom)
            and stmt.level == 0
            and stmt.module == "ocx_sdk._generated"
            and [(a.name, a.asname) for a in stmt.names] == [(name, f"_{name}")]
        ):
            seen["module import"] = True
        elif (
            isinstance(stmt, ast.ImportFrom)
            and stmt.level == 0
            and stmt.module == module
            and [a.name for a in stmt.names] == ["*"]
        ):
            seen["star import"] = True
        elif (
            isinstance(stmt, (ast.Assign, ast.AnnAssign))
            and stmt.value is not None
            and ast.unparse(stmt.value) == "[]"
            and ast.unparse(stmt).startswith("__all__")
        ):
            seen["__all__ = []"] = True
        elif isinstance(stmt, ast.AugAssign) and ast.unparse(stmt) == f"__all__ += _{name}.__all__":
            seen["__all__ extension"] = True
        else:
            problems.append((stmt.lineno, f"facade {name} holds more than its re-export of _generated.{name}"))
    missing = [k for k, v in seen.items() if not v]
    if missing and not problems:
        problems.append((1, f"facade {name} lacks its re-export of _generated.{name}: missing {', '.join(missing)}"))
    return problems


def _line_of(text: str, needle: str) -> int:
    return next((n for n, line in enumerate(text.splitlines(), 1) if line.lstrip().startswith(needle)), 1)


def scan_pyproject(root: Path) -> list[str]:
    """Findings in pyproject.toml."""
    path = root / "pyproject.toml"
    try:
        text = path.read_text(encoding="utf-8")
        project = tomllib.loads(text).get("project", {})
    except (OSError, tomllib.TOMLDecodeError) as error:
        return [f"pyproject.toml:1: missing or unreadable: {error}"]
    findings = []
    if project.get("dependencies"):
        findings.append(f"pyproject.toml:{_line_of(text, 'dependencies')}: [project] dependencies must be empty")
    if project.get("optional-dependencies"):
        line = _line_of(text, "[project.optional-dependencies]")
        findings.append(f"pyproject.toml:{line}: [project.optional-dependencies] must not exist")
    if {"dependencies", "optional-dependencies"} & set(project.get("dynamic", [])):
        findings.append(
            f"pyproject.toml:{_line_of(text, 'dynamic')}: [project] dynamic must not list a dependency field"
        )
    return findings


def scan_source(root: Path) -> list[str]:
    """Findings in the package source."""
    findings = []
    for path in sorted((root / PACKAGE).rglob("*.py")):
        rel = path.relative_to(root).as_posix()
        generated = rel.startswith(GENERATED)
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=rel)
        except SyntaxError as error:
            findings.append(f"{rel}:{error.lineno or 1}: does not parse: {error.msg}")
            continue
        aliases, docs = Aliases(tree), _docstrings(tree)
        found: list[tuple[int, str]] = []
        for node in ast.walk(tree):
            checks = [_import_finding(node)]
            if not generated:
                checks += [_process_finding(node, aliases), _message_finding(node)]
            if _is_provision(rel):
                checks.append(_machine_finding(node, aliases, docs))
            found += [(getattr(node, "lineno", 0), why) for why in checks if why]
        stem = path.stem if path.parent.name == "ocx_sdk" else ""
        if stem in FACADES:
            found += _facade_findings(stem, tree)
        if stem in CARVE_OUTS:
            for stmt in tree.body:
                if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and not stmt.name.startswith(
                    "_"
                ):
                    if stmt.name not in CARVE_OUTS[stem]:
                        kind = "class" if isinstance(stmt, ast.ClassDef) else "function"
                        listed = ", ".join(f"{stem}.{n}" for n in sorted(CARVE_OUTS[stem]))
                        found.append((stmt.lineno, f"{kind} {stmt.name} is not a listed carve-out ({listed})"))
        findings += [f"{rel}:{line}: {why}" for line, why in sorted(set(found))]
    return findings


def scan(root: Path) -> list[str]:
    """All findings under the root."""
    return scan_pyproject(root) + scan_source(root)


def main(root: Path | None = None) -> int:
    """Run the family check; the exit code."""
    findings = scan(root or Path(__file__).resolve().parents[1])
    if findings:
        print("\n".join(findings), file=sys.stderr)
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
