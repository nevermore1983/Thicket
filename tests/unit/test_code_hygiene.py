"""Automatic checks for slips that crept in during development (see the self-review list).

Each of these was found in a new file at least once before it was committed."""

import ast
import re
from pathlib import Path

SRC = Path(__file__).parents[2] / "src" / "wildlife"
FILES = sorted(SRC.rglob("*.py"))


def offending(pattern: str) -> list[str]:
    rx = re.compile(pattern, re.MULTILINE)
    return [
        f"{f.relative_to(SRC)}:{text[: m.start()].count(chr(10)) + 1}"
        for f in FILES
        for text in [f.read_text(encoding="utf-8")]
        for m in rx.finditer(text)
    ]


def test_no_placeholder_functions():
    assert offending(r"^\s*def _?unused\w*\(") == []


def test_no_sql_alias_string_hacks():
    assert offending(r"""\.replace\(["']\w+\.["']""") == []


def test_no_dataclass_on_qt_classes():
    assert offending(r"^@dataclass[^\n]*\nclass \w+\(Q\w+") == []


def test_no_dead_conditions():
    """`x if False else y` or `assert ... or True` never test anything, and `if True:`
    is a leftover from keeping code indented (it nearly reached a script once)."""
    root = SRC.parents[1]
    everything = (
        FILES + sorted((root / "tests").rglob("*.py")) + sorted((root / "scripts").glob("*.py"))
    )
    rx = re.compile(r"\bif False\b|\bor True\b|^\s*if True:")
    found = [
        f"{f.name}:{n}"
        for f in everything
        if f.name != "test_code_hygiene.py"
        for n, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1)
        if rx.search(line)
    ]
    assert found == []


def test_no_dunder_imports():
    """`__import__("x").y` inside an expression: a plain import says the same, readably."""
    root = SRC.parents[1]
    files = FILES + sorted((root / "tests").rglob("*.py")) + sorted((root / "scripts").glob("*.py"))
    found = [
        f"{f.name}:{n}"
        for f in files
        if f.name != "test_code_hygiene.py"
        for n, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1)
        if "__import__(" in line
    ]
    assert found == []


def test_windows_opened_with_exec_are_freed():
    """A dialog or menu opened with exec() is kept for as long as its parent lives, and
    its parent is usually a page, kept until Thicket closes: each opening left one more
    behind (docs/35-tidy-up-plan.md, section 2). So every exec() runs inside
    `with freed_after(window)` (ui/components/common.py), except Qt's event loops."""
    event_loops = {"app", "loop"}

    def frees(node: ast.AST, name: str) -> bool:
        return isinstance(node, ast.With) and any(
            isinstance(call := item.context_expr, ast.Call)
            and isinstance(call.func, ast.Name)
            and call.func.id == "freed_after"
            and any(
                isinstance(n, ast.Name) and n.id == name
                for n in (item.optional_vars, *call.args[:1])
            )
            for item in node.items
        )

    def calls(node: ast.AST, ancestors: tuple[ast.AST, ...]):
        for child in ast.iter_child_nodes(node):
            yield child, ancestors
            yield from calls(child, (*ancestors, child))

    found = []
    for f in FILES:
        for node, ancestors in calls(ast.parse(f.read_text(encoding="utf-8")), ()):
            if not (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr == "exec"
            ):
                continue
            window = node.func.value
            if isinstance(window, ast.Name) and (
                window.id in event_loops or any(frees(a, window.id) for a in ancestors)
            ):
                continue
            found.append(f"{f.relative_to(SRC)}:{node.lineno}")
    assert found == []
