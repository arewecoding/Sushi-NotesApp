"""Static dependency checks for Sushi's incremental package migration.

The checker uses the standard library only so it can run before development
dependencies are installed. It accepts both the current legacy modules and the
target package hierarchy, enforcing boundaries as target packages appear.
"""

from __future__ import annotations

import ast
import sys
from dataclasses import dataclass
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PYTHON_PACKAGE = ROOT / "src-tauri" / "src-python" / "sushi"


@dataclass(frozen=True)
class Violation:
    path: Path
    line: int
    message: str

    def render(self) -> str:
        relative = self.path.relative_to(ROOT)
        return f"{relative}:{self.line}: {self.message}"


def _module_for(path: Path) -> str:
    relative = path.relative_to(PYTHON_PACKAGE).with_suffix("")
    parts = list(relative.parts)
    if parts[-1] == "__init__":
        parts.pop()
    return ".".join(("sushi", *parts))


def _imports(tree: ast.AST) -> list[tuple[str, int]]:
    found: list[tuple[str, int]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found.extend((alias.name, node.lineno) for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            found.append((node.module, node.lineno))
    return found


def _belongs_to(module: str, package: str) -> bool:
    return module == package or module.startswith(f"{package}.")


def check_python_boundaries() -> list[Violation]:
    violations: list[Violation] = []
    for path in sorted(PYTHON_PACKAGE.rglob("*.py")):
        if "__pycache__" in path.parts:
            continue
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        except (OSError, SyntaxError, UnicodeError) as exc:
            violations.append(Violation(path, 1, f"cannot parse module: {exc}"))
            continue

        owner = _module_for(path)
        for imported, line in _imports(tree):
            # Legacy rule that must hold throughout the migration.
            if owner.endswith("_service") and _belongs_to(imported, "sushi.commands"):
                violations.append(
                    Violation(path, line, "service modules must not import IPC commands")
                )

            if _belongs_to(owner, "sushi.domains") and (
                _belongs_to(imported, "sushi.ipc")
                or _belongs_to(imported, "sushi.application")
            ):
                violations.append(
                    Violation(path, line, "domains must not depend on application or IPC")
                )

            if _belongs_to(owner, "sushi.infrastructure") and any(
                _belongs_to(imported, forbidden)
                for forbidden in ("sushi.application", "sushi.ipc", "sushi.domains")
            ):
                violations.append(
                    Violation(path, line, "infrastructure must not depend on upper layers")
                )

            if _belongs_to(owner, "sushi.shared") and any(
                _belongs_to(imported, forbidden)
                for forbidden in (
                    "sushi.application",
                    "sushi.ipc",
                    "sushi.domains",
                    "sushi.infrastructure",
                )
            ):
                violations.append(
                    Violation(path, line, "shared primitives must not depend on app layers")
                )
    return violations


def registered_command_names() -> list[str]:
    """Return statically registered command function names.

    This deliberately avoids importing PyTauri or starting application services.
    It scans all command modules, supporting both the legacy module and the
    future ``sushi.ipc.commands`` package.
    """
    candidates = [PYTHON_PACKAGE / "commands.py"]
    command_package = PYTHON_PACKAGE / "ipc" / "commands"
    if command_package.exists():
        candidates.extend(command_package.rglob("*.py"))

    names: list[str] = []
    for path in candidates:
        if not path.exists():
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in tree.body:
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            for decorator in node.decorator_list:
                if (
                    isinstance(decorator, ast.Call)
                    and isinstance(decorator.func, ast.Attribute)
                    and decorator.func.attr == "command"
                ):
                    names.append(node.name)
                    break
    return names


def facade_command_modules() -> set[str]:
    """Return command modules imported by the compatibility facade."""
    facade = PYTHON_PACKAGE / "commands.py"
    tree = ast.parse(facade.read_text(encoding="utf-8"), filename=str(facade))
    modules: set[str] = set()
    for node in tree.body:
        if (
            isinstance(node, ast.ImportFrom)
            and node.module == "sushi.ipc.commands"
        ):
            modules.update(alias.name for alias in node.names)
    return modules


def run() -> int:
    violations = check_python_boundaries()
    command_names = registered_command_names()
    duplicates = sorted({name for name in command_names if command_names.count(name) > 1})
    for name in duplicates:
        violations.append(
            Violation(PYTHON_PACKAGE / "commands.py", 1, f"duplicate IPC command: {name}")
        )

    if not command_names:
        violations.append(
            Violation(PYTHON_PACKAGE / "commands.py", 1, "no IPC commands registered")
        )

    if violations:
        for violation in violations:
            print(violation.render())
        print(f"architecture check failed: {len(violations)} violation(s)")
        return 1

    print(
        "architecture check passed: "
        f"{len(command_names)} unique IPC command(s), no dependency violations"
    )
    return 0


if __name__ == "__main__":
    sys.exit(run())
