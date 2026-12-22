"""Public preference operations with synthetic catalog identities only."""

import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


class FavoritesTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name)
        self.catalog = self.folder / "catalog.toml"
        self.catalog.write_bytes(b"# synthetic catalog identity\n")
        self.path = self.folder / "favorites.json"

    def test_missing_toggle_reload_and_catalog_binding(self):
        from retrostation.favorites import load_favorites, toggle_favorite
        from retrostation.profiles import ConfigError
        self.assertEqual(load_favorites(self.path, self.catalog), frozenset())
        self.assertFalse(self.path.exists())
        self.assertEqual(toggle_favorite(self.path, self.catalog, "game-one"), {"game-one"})
        self.assertEqual(load_favorites(self.path, self.catalog), {"game-one"})
        self.assertEqual(toggle_favorite(self.path, self.catalog, "game-two"), {"game-one", "game-two"})
        before = self.path.read_bytes()
        with self.assertRaisesRegex(ConfigError, "different catalog"):
            toggle_favorite(self.path, self.folder / "other.toml", "game-one")
        self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual(toggle_favorite(self.path, self.catalog, "game-one"), {"game-two"})
        self.assertEqual(load_favorites(self.path, self.catalog), {"game-two"})
        self.assertEqual(self.catalog.read_bytes(), b"# synthetic catalog identity\n")

    def test_invalid_existing_preferences_are_not_overwritten(self):
        from retrostation.favorites import load_favorites, toggle_favorite
        from retrostation.profiles import ConfigError
        valid = {"version": 1, "catalog": str(self.catalog.resolve()), "games": ["old-id"]}
        duplicate = json.dumps(valid)[:-1] + ', "games": ["discarded"]}'
        documents = [b"\xff", b"{", b"[]", duplicate.encode()]
        for fields in ({"version": True}, {"games": ["old-id", "old-id"]},
                       {"games": [1]}, {"games": [" "]}, {"games": ["bad\nname"]},
                       {"games": ["bad\ud800"]},
                       {"games": "not a list"}, {"extra": 1}):
            documents.append(json.dumps(dict(valid, **fields)).encode())
        for data in documents:
            with self.subTest(data=data):
                self.path.write_bytes(data)
                before = set(self.folder.iterdir())
                for operation in (lambda: load_favorites(self.path, self.catalog),
                                  lambda: toggle_favorite(self.path, self.catalog, "new-id")):
                    with self.assertRaises(ConfigError):
                        operation()
                    self.assertEqual(self.path.read_bytes(), data)
                    self.assertEqual(set(self.folder.iterdir()), before)

    def test_failed_flush_or_replace_preserves_original_and_cleans_temporary(self):
        from retrostation.favorites import load_favorites, toggle_favorite
        from retrostation.profiles import ConfigError
        toggle_favorite(self.path, self.catalog, "old-id")
        original = self.path.read_bytes()
        before = set(self.folder.iterdir())
        for failure in ("os.fsync", "os.replace"):
            with self.subTest(failure=failure), patch("retrostation.favorites." + failure,
                                                     side_effect=OSError("synthetic failure")):
                with self.assertRaisesRegex(ConfigError, "Cannot update favorites"):
                    toggle_favorite(self.path, self.catalog, "new-id")
            self.assertEqual(self.path.read_bytes(), original)
            self.assertEqual(set(self.folder.iterdir()), before)
            self.assertEqual(load_favorites(self.path, self.catalog), {"old-id"})
        self.assertEqual(toggle_favorite(self.path, self.catalog, "new-id"), {"old-id", "new-id"})

    def test_catalog_destination_and_invalid_new_id_are_refused(self):
        from retrostation.favorites import toggle_favorite
        from retrostation.profiles import ConfigError
        original = self.catalog.read_bytes()
        with self.assertRaisesRegex(ConfigError, "separate"):
            toggle_favorite(self.catalog, self.catalog, "game")
        self.assertEqual(self.catalog.read_bytes(), original)
        for identifier in ("", " ", "bad\nname", 1):
            with self.subTest(identifier=identifier), self.assertRaises(ConfigError):
                toggle_favorite(self.path, self.catalog, identifier)
        self.assertFalse(self.path.exists())


if __name__ == "__main__":
    unittest.main()
