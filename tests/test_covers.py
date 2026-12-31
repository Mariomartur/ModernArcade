"""Local cover lookup uses synthetic files only, never game paths."""

from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))


class CoverTests(unittest.TestCase):
    def test_order_and_safe_canonical_lookup(self):
        from retrostation.covers import cover_path, cover_root
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "covers"
            root.mkdir()
            for name in ("safe.png", "safe.jpg", "safe.jpeg", "other.jpeg"):
                (root / name).write_bytes(b"synthetic")
            canonical = cover_root(root)
            self.assertEqual(cover_path(canonical, "safe"), root / "safe.png")
            (root / "safe.png").unlink()
            self.assertEqual(cover_path(canonical, "safe"), root / "safe.jpg")
            self.assertEqual(cover_path(canonical, "other"), root / "other.jpeg")
            for identifier in ("../escape", "a/b", "a\\b", ".", "a.b", "é", "C:drive", ""):
                with self.subTest(identifier=identifier):
                    self.assertIsNone(cover_path(canonical, identifier))
            self.assertIsNone(cover_path(canonical, "missing"))

    def test_symlink_escape_is_not_selected(self):
        from retrostation.covers import cover_path, cover_root
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            root = folder / "covers"
            root.mkdir()
            outside = folder / "outside.png"
            outside.write_bytes(b"synthetic outside")
            try:
                (root / "linked.png").symlink_to(outside)
            except (OSError, NotImplementedError) as error:
                self.skipTest(f"symlinks unavailable: {error}")
            self.assertIsNone(cover_path(cover_root(root), "linked"))
            self.assertEqual(outside.read_bytes(), b"synthetic outside")

    def test_invalid_root_is_refused_without_creating_files(self):
        from retrostation.covers import cover_root
        from retrostation.profiles import ConfigError
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "absent"
            with self.assertRaisesRegex(ConfigError, "Covers must be an existing directory"):
                cover_root(path)
            self.assertFalse(path.exists())
            path.write_bytes(b"not a directory")
            with self.assertRaisesRegex(ConfigError, "Covers must be an existing directory"):
                cover_root(path)
            self.assertEqual(path.read_bytes(), b"not a directory")


if __name__ == "__main__":
    unittest.main()
