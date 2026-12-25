"""Checks of the in-game scripts that need no server."""

from __future__ import annotations

import ast
import builtins
from pathlib import Path
import runpy
import sys
import types
import unittest
from unittest import mock


ROOT = Path(__file__).resolve().parents[2]
MAPS = ROOT / "maps"


def bound_names(tree: ast.AST) -> set[str]:
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
            names.add(node.name)
        elif isinstance(node, ast.Name) and not isinstance(node.ctx, ast.Load):
            names.add(node.id)
        elif isinstance(node, ast.arg):
            names.add(node.arg)
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            names |= {(a.asname or a.name).split(".")[0] for a in node.names}
    return names


def missing_modules(tree: ast.AST, exported: dict[str, set[str]]) -> set[str]:
    """Return the standard modules that a script uses without importing them."""

    known = bound_names(tree) | set(dir(builtins))
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.names[0].name == "*":
            known |= exported.get((node.module or "").split(".")[-1], set())
    return {
        node.id
        for node in ast.walk(tree)
        if isinstance(node, ast.Name)
        and node.id in sys.stdlib_module_names
        and node.id not in known
    }


class PythonScriptsTest(unittest.TestCase):
    def test_scripts_import_the_standard_modules_they_use(self):
        trees = {
            path: ast.parse(path.read_text(encoding="utf-8"))
            for path in sorted(MAPS.rglob("*.py"))
        }
        exported = {path.stem: bound_names(tree) for path, tree in trees.items()}

        self.assertGreater(len(trees), 100)
        self.assertEqual(
            {},
            {
                path.relative_to(ROOT).as_posix(): missing
                for path, tree in trees.items()
                if (missing := missing_modules(tree, exported))
            },
        )

    def test_missing_module_is_found(self):
        script = "from Atrinik import *\nfrom Helper import *\nrandom.choice([1])\n"
        tree = ast.parse(script)

        self.assertEqual({"random"}, missing_modules(tree, {}))
        self.assertEqual(set(), missing_modules(tree, {"Helper": {"random"}}))
        self.assertEqual(
            set(), missing_modules(ast.parse("import random\n" + script), {})
        )

    def test_guard_shouts_at_its_enemy(self):
        def replies(race: str) -> set[str]:
            guard = mock.Mock()
            guard.enemy.race = race
            modules = {
                "Atrinik": types.ModuleType("Atrinik"),
                "Guard": types.ModuleType("Guard"),
            }
            modules["Guard"].Guard = object
            offered = []

            def choice(options):
                offered.extend(options)
                return options[-1]

            with (
                mock.patch.dict(sys.modules, modules),
                mock.patch("random.choice", choice),
            ):
                runpy.run_path(
                    str(MAPS / "python" / "generic" / "guard.py"),
                    init_globals={"activator": object(), "me": guard, "msg": "hello"},
                )
            guard.Say.assert_called_once_with(offered[-1])
            return set(offered)

        self.assertEqual(
            {"Begone, evil spawn of the devil!"}, replies("demon") - replies("human")
        )


if __name__ == "__main__":
    unittest.main()
