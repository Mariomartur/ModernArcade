"""Read-only catalog list filtering through the public CLI, using synthetic fixtures."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]


class CatalogSearchTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.folder = Path(scratch.name)
        self.config = self.folder / "profiles.toml"
        self.catalog = self.folder / "catalog.toml"
        self.marker = self.folder / "launched"
        (self.folder / "synthetic.bin").write_bytes(b"do not open")
        command = [sys.executable, "-c", f"open({str(self.marker)!r}, 'w').close()", "{game}"]
        self.config.write_text(
            '[[systems]]\nid = "nes"\nname = "NES"\nemulator = "Fixture"\n'
            f'command = {json.dumps(command)}\n'
            '[[systems]]\nid = "gb"\nname = "GB"\nemulator = "Fixture"\n'
            '[[systems]]\nid = "empty"\nname = "Empty"\nemulator = "Fixture"\n', encoding="utf-8")
        self.catalog.write_text(
            '[[games]]\nid = "one"\ntitle = "Straße [1]"\nsystem = "nes"\npath = "one.bin"\n'
            '[[games]]\nid = "two"\ntitle = "ALPHA.*"\nsystem = "gb"\npath = "two.bin"\n'
            '[[games]]\nid = "three"\ntitle = "alpha beta"\nsystem = "nes"\npath = "three.bin"\n',
            encoding="utf-8")

    def snapshot(self):
        return {p.name: p.read_bytes() if p.is_file() else None for p in self.folder.iterdir()}

    def row(self, identifier, title, system):
        return f"{identifier}\t{title}\t{system}\t{self.folder / (identifier + '.bin')}\n"

    def invoke(self, *args):
        before = self.snapshot()
        env = dict(os.environ, PYTHONPATH=str(ROOT / "src"), PYTHONDONTWRITEBYTECODE="1",
                   PYTHONIOENCODING="utf-8", COLUMNS="100")
        result = subprocess.run(
            [sys.executable, "-B", "-m", "retrostation.catalog", "--config", str(self.config),
             "--catalog", str(self.catalog), *args], cwd=self.folder, env=env,
            capture_output=True, text=True, encoding="utf-8", check=False)
        self.assertEqual(self.snapshot(), before)
        self.assertFalse(self.marker.exists())
        self.assertNotIn("Traceback", result.stderr)
        return result

    def success(self, output, *args):
        result = self.invoke("list", *args)
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, output, ""))

    def rejected(self, error, *args):
        result = self.invoke(*args)
        self.assertEqual((result.returncode, result.stdout), (2, ""))
        self.assertTrue(result.stderr.startswith("usage: "), result.stderr)
        self.assertTrue(result.stderr.endswith(f"error: {error}\n"), result.stderr)

    def test_unfiltered_order_and_empty_query_preserve_list(self):
        rows = (self.row("one", "Straße [1]", "nes")
                + self.row("two", "ALPHA.*", "gb")
                + self.row("three", "alpha beta", "nes"))
        self.success(rows)
        self.success(rows, "--search", "")

    def test_literal_title_substring_unicode_casefold_and_no_id_path_match(self):
        self.success(self.row("one", "Straße [1]", "nes"), "--search", "STRASSE")
        self.success(self.row("two", "ALPHA.*", "gb"), "--search", ".*")
        self.success("", "--search", "alpha.*beta")
        self.success("", "--search", "one.bin")
        self.success("", "--search", "three")
        self.success(self.row("three", "alpha beta", "nes"), "--search", "a beta")
        self.success("", "--search", " alpha")

    def test_title_search_ignores_composed_and_decomposed_accents(self):
        self.catalog.write_text(self.catalog.read_text(encoding="utf-8").replace(
            "Straße [1]", "Pokémon Ñ [1]"), encoding="utf-8")
        for query in ("pokemon n", "POKÉMON Ñ", "Poke\u0301mon N\u0303"):
            with self.subTest(query=query):
                self.success(self.row("one", "Pokémon Ñ [1]", "nes"), "--search", query)
        self.catalog.write_text(self.catalog.read_text(encoding="utf-8").replace(
            "Pokémon", "Poke\u0301mon"), encoding="utf-8")
        self.success(self.row("one", "Poke\u0301mon Ñ [1]", "nes"), "--search", "POKEMON")

    def test_system_and_combined_filters_and_empty_results(self):
        self.success(self.row("one", "Straße [1]", "nes")
                     + self.row("three", "alpha beta", "nes"), "--system", "nes")
        self.success(self.row("three", "alpha beta", "nes"),
                     "--system", "nes", "--search", "ALPHA")
        self.success("", "--system", "nes", "--search", ".*")
        self.success("", "--system", "empty")
        self.success("", "--search", "unmatched")
        self.rejected("Unknown system: NES", "list", "--system", "NES")
        self.rejected("Unknown system: absent", "list", "--system", "absent")
        self.catalog.write_text("", encoding="utf-8")
        self.success("", "--system", "nes", "--search", "anything")

    def test_repeated_flags_and_other_commands_reject_without_mutation(self):
        self.rejected("--search must be provided exactly once", "list", "--search", "a", "--search", "b")
        self.rejected("--system must be provided exactly once", "list", "--system", "nes", "--system", "gb")
        for args in (("preview", "--game-id", "one", "--search", "x"),
                     ("preview", "--game-id", "one", "--system", "nes"),
                     ("add", "--id", "new", "--title", "New", "--system", "nes",
                      "--path", "new.bin", "--search", "x")):
            with self.subTest(args=args):
                result = self.invoke(*args)
                self.assertEqual((result.returncode, result.stdout), (2, ""))
                self.assertIn("unrecognized arguments: ", result.stderr)

    def test_full_metadata_validation_precedes_filtering(self):
        self.catalog.write_text(self.catalog.read_text(encoding="utf-8")
                                + '[[games]]\nid = "bad"\ntitle = "Hidden"\nsystem = "absent"\npath = "bad.bin"\n',
                                encoding="utf-8")
        self.rejected("Unknown system: absent", "list", "--system", "nes", "--search", "STRASSE")
        self.config.write_text(self.config.read_text(encoding="utf-8") + '[unexpected]\n', encoding="utf-8")
        result = self.invoke("list", "--search", "no match")
        self.assertEqual((result.returncode, result.stdout), (2, ""))
        self.assertTrue(result.stderr.endswith("error: Unknown profile field: unexpected\n"),
                        result.stderr)

    def test_list_help_names_filters(self):
        result = self.invoke("list", "--help")
        self.assertEqual((result.returncode, result.stderr), (0, ""))
        self.assertIn("--search", result.stdout)
        self.assertIn("--system", result.stdout)


if __name__ == "__main__":
    unittest.main()
