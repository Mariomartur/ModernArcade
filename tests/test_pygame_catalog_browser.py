"""Read-only catalog browser: public CLI and injected window boundary."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest

from test_pygame_menu import FakeControllers, FakePygame as BasePygame


class FakePygame(BasePygame):
    KEYDOWN, TEXTINPUT = 3, 4
    K_F2, K_RETURN, K_ESCAPE, K_BACKSPACE, K_DELETE, K_LEFT, K_RIGHT = range(100, 107)
    K_f, K_F3 = 107, 108
    CONTROLLER_BUTTON_X, CONTROLLER_BUTTON_Y = 14, 15
    CONTROLLER_BUTTON_START, CONTROLLER_BUTTON_DPAD_LEFT, CONTROLLER_BUTTON_DPAD_RIGHT = 16, 17, 18

    def __init__(self):
        super().__init__()
        self.text_calls = []
        self.captions = []
        self.key = SimpleNamespace(
            start_text_input=lambda: self.text_calls.append("start"),
            stop_text_input=lambda: self.text_calls.append("stop"))
        self.display.set_caption = self.caption
        self.draw = SimpleNamespace(lines=lambda surface, color, closed, points, width: None)

    def caption(self, title):
        self.calls.append("caption")
        self.captions.append(title)


def key(name):
    return SimpleNamespace(type=FakePygame.KEYDOWN, key=getattr(FakePygame, "K_" + name))


def text(value):
    return SimpleNamespace(type=FakePygame.TEXTINPUT, text=value)

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


class BrowserTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name)
        self.config = self.folder / "profiles.toml"
        self.catalog = self.folder / "catalog.toml"
        self.game = self.folder / "synthetic.bin"
        self.marker = self.folder / "executed"
        self.game.write_bytes(b"synthetic, not a ROM")
        script = f"from pathlib import Path; Path({str(self.marker)!r}).write_text('executed')"
        self.command = [sys.executable, "-c", script, "{game}"]
        self.config.write_text("".join(
            f'[[systems]]\nid="s{i}"\nname="System {i}"\nemulator="Fixture"\n'
            + (f'command={json.dumps(self.command)}\n' if i != 1 else "")
            for i in range(8)), encoding="utf-8")
        self.catalog.write_text("".join(
            f'[[games]]\nid="g{i}_{j}"\ntitle="Game {i}-{j}"\nsystem="s{i}"\n'
            f'path="{"synthetic.bin" if j == 0 else "absent.bin"}"\n'
            for i in range(8) for j in range(8 if i == 0 else 1)), encoding="utf-8")
        self.before = {p.name: p.read_bytes() for p in (self.config, self.catalog, self.game)}

    def unchanged(self):
        self.assertEqual({p.name: p.read_bytes() for p in (self.config, self.catalog, self.game)}, self.before)
        self.assertEqual(set(self.folder.iterdir()), {self.config, self.catalog, self.game})

    def window(self, *buttons, pygame=None, events=None, **filters):
        from retrostation.pygame_catalog_browser import run_browser_window
        pygame = pygame or FakePygame()
        pygame.font = SimpleNamespace(Font=lambda family, size: SimpleNamespace(
            render=lambda text, antialias, color: text, size=lambda text: (len(text) * 4, 36)))
        inputs = events if events is not None else [
            SimpleNamespace(type=pygame.CONTROLLERBUTTONDOWN, button=b) for b in buttons]
        pygame.batches = [[event] for event in inputs] + [[SimpleNamespace(type=pygame.QUIT)]]
        state = run_browser_window(self.config, self.catalog, pygame, FakeControllers(pygame.calls), **filters)
        self.unchanged()
        self.assertEqual([call for call in pygame.calls if call != "caption"],
                         ["pygame.init", "controller.init", "controller.open",
                          "controller.close", "controller.quit", "pygame.quit"])
        self.assertTrue(pygame.captions)
        return state, pygame.screen.frames

    def cover_fixture(self, sizes):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        folder = Path(temporary.name)
        for name in sizes:
            (folder / name).write_bytes(b"synthetic cover")
        original = {name: (folder / name).read_bytes() for name in sizes}
        return folder, original

    def cover_window(self, folder, sizes, *buttons, indexed=False, conversions=None, **kwargs):
        from retrostation.pygame_catalog_browser import run_browser_window
        pygame = FakePygame()
        pygame.font = SimpleNamespace(Font=lambda family, size: SimpleNamespace(
            render=lambda text, antialias, color: text, size=lambda text: (len(text) * 9, 36)))
        images = []
        scaling = []
        class Surface:
            def __init__(self, size, bits=24, alpha=False):
                self.size, self.bits, self.alpha = size, bits, alpha
            def get_size(self):
                return self.size
            def convert_alpha(self):
                if conversions is not None:
                    conversions.append((self.bits, self.alpha))
                return Surface(self.size, 32, self.alpha)
        def load(path):
            images.append(Path(path))
            if Path(path).name == "g0_1.jpg":
                raise OSError("synthetic broken image")
            return Surface(sizes[Path(path).name], 8 if indexed else 24, indexed)
        def scale(surface, size):
            if surface.bits not in (24, 32):
                raise ValueError("smoothscale needs 24/32-bit input")
            if indexed:
                self.assertTrue(surface.alpha)
            scaling.append((surface.get_size(), size))
            return Surface(size)
        pygame.error = OSError
        pygame.image = SimpleNamespace(load=load)
        pygame.transform = SimpleNamespace(smoothscale=scale)
        positions = []
        original_blit = pygame.screen.blit
        def blit(value, position):
            positions.append((len(pygame.screen.frames), value, position))
            original_blit(value, position)
        pygame.screen.blit = blit
        pygame.batches = [[SimpleNamespace(type=pygame.CONTROLLERBUTTONDOWN, button=b)]
                          for b in buttons] + [[SimpleNamespace(type=pygame.QUIT)]]
        state = run_browser_window(self.config, self.catalog, pygame, FakeControllers(pygame.calls),
                                   covers=folder, **kwargs)
        self.unchanged()
        self.assertFalse(self.marker.exists())
        return state, pygame.screen.frames, positions, images, scaling

    def test_indexed_png_is_normalized_before_scaling_in_list_and_preview(self):
        sizes = {"g0_0.png": (180, 240)}
        folder, before = self.cover_fixture(sizes)
        conversions = []
        state, frames, positions, images, scaling = self.cover_window(
            folder, sizes, 12, 12, 13, indexed=True, conversions=conversions)
        self.assertEqual((state.screen, state.game_index), ("games", 0))
        self.assertEqual([path.name for path in images], ["g0_0.png"])
        self.assertEqual(conversions, [(8, True)])
        self.assertEqual(scaling, [((180, 240), (168, 224))])
        self.assertTrue(all("No cover" not in frame for frame in frames))
        for frame in range(3):
            self.assertTrue(any(not isinstance(value, str) and value.get_size() == (168, 224)
                                for value in frames[frame]))
        self.assertEqual((folder / "g0_0.png").read_bytes(), before["g0_0.png"])
        self.assertEqual(set(folder.iterdir()), {folder / "g0_0.png"})

    def test_cover_panel_on_list_and_preview_navigates_caches_and_falls_back(self):
        sizes = {"g0_0.png": (800, 400), "g0_1.jpg": (40, 100), "g0_1.jpeg": (60, 60)}
        folder, before = self.cover_fixture(sizes)
        state, frames, positions, images, scaling = self.cover_window(
            folder, sizes,
            12, 12, 13, 11, 12, 13, 10)
        self.assertEqual(state.screen, "games")
        self.assertEqual([p.name for p in images], ["g0_0.png", "g0_1.jpg", "g0_0.png"])
        self.assertEqual(scaling, [((800, 400), (168, 84)), ((800, 400), (168, 84))])
        for frame in (0, 2, 6):
            self.assertTrue(any(isinstance(value, str) and value.startswith("> Game 0-0")
                                for value in frames[frame]))
        self.assertIn("PREVIEW ONLY - NO LAUNCH", frames[1])
        self.assertIn("No cover", frames[3])
        self.assertIn("No cover", frames[4])
        self.assertIn("No cover", frames[5])
        for frame in (0, 1, 2, 6):
            self.assertTrue(any(not isinstance(value, str) for value in frames[frame]))
        self.assertEqual({name: (folder / name).read_bytes() for name in before}, before)
        self.assertEqual(set(folder.iterdir()), {folder / name for name in before})
        for frame, value, (x, y) in positions:
            if isinstance(value, str) and value != "No cover" and frame in range(7):
                self.assertLessEqual(x + len(value) * 9, 440)
            elif not isinstance(value, str):
                self.assertGreaterEqual(x, 448)
                self.assertLessEqual(x + value.get_size()[0], 616)
                self.assertLessEqual(y + value.get_size()[1], 256)

    def test_missing_cover_is_placeholder_without_loading_or_writing(self):
        folder, before = self.cover_fixture({"unselected.png": (30, 30)})
        _, frames, _, images, scaling = self.cover_window(folder, {"unselected.png": (30, 30)},
                                                            12, 12, 13, 11, 12)
        self.assertTrue(all("No cover" in frame for frame in frames))
        self.assertEqual(images, [])
        self.assertEqual(scaling, [])
        self.assertEqual((folder / "unselected.png").read_bytes(), before["unselected.png"])

    def test_unsafe_id_does_not_load_image_or_change_catalog(self):
        original = self.catalog.read_text(encoding="utf-8")
        self.catalog.write_text(original.replace('id="g0_0"', 'id="../unsafe"'), encoding="utf-8")
        self.before["catalog.toml"] = self.catalog.read_bytes()
        folder, before = self.cover_fixture({"g0_0.png": (40, 40)})
        _, frames, _, images, _ = self.cover_window(folder, {"g0_0.png": (40, 40)}, 12)
        self.assertIn("No cover", frames[0])
        self.assertEqual(images, [])
        self.assertEqual((folder / "g0_0.png").read_bytes(), before["g0_0.png"])

    def test_cover_layout_truncates_titles_and_wraps_scrollable_json(self):
        self.catalog.write_text(self.catalog.read_text(encoding="utf-8").replace(
            "Game 0-0", "A very long synthetic game title " * 8), encoding="utf-8")
        self.before["catalog.toml"] = self.catalog.read_bytes()
        folder, _ = self.cover_fixture({"g0_0.png": (40, 100)})
        _, frames, positions, images, scaling = self.cover_window(
            folder, {"g0_0.png": (40, 100)}, 12, 12, 11, 13)
        self.assertTrue(frames[0][0].endswith("..."))
        self.assertTrue(frames[1][1].endswith("..."))
        self.assertEqual([p.name for p in images], ["g0_0.png"])
        self.assertEqual(scaling, [((40, 100), (89, 224))])
        for frame, value, (x, y) in positions:
            if isinstance(value, str):
                self.assertLessEqual(x + len(value) * 9, 440)
        self.assertNotEqual(frames[1][2:6], frames[2][2:6])

    def test_cover_opt_out_preserves_layout_and_never_uses_image_api(self):
        _, frames = self.window(12, 12)
        self.assertEqual(frames[0], ("> Game 0-0", *[f"  Game 0-{j}" for j in range(1, 6)]))
        self.assertIn("Game 0-0 (System 0)", frames[1])

    def test_cover_root_preflight_rejects_before_pygame(self):
        from retrostation.pygame_catalog_browser import run_browser_window
        from retrostation.profiles import ConfigError
        pygame = FakePygame()
        with self.assertRaisesRegex(ConfigError, "Covers must be an existing directory"):
            run_browser_window(self.config, self.catalog, pygame, FakeControllers(pygame.calls),
                               covers=self.folder / "absent")
        self.assertEqual(pygame.calls, [])
        self.unchanged()

    def test_wrap_scroll_and_return_to_same_visible_game_without_launch(self):
        state, frames = self.window(10, 12, 13, 11, 12, *([11] * 7), 11, 10, 12, 12, 11, 10, 13, 13, 12)
        self.assertEqual((state.screen, state.system_index, state.game_index), ("games", 0, 0))
        self.assertEqual(frames[0], tuple((">" if i == 7 else " ") + f" System {i}" for i in range(2, 8)))
        self.assertEqual(frames[1], ("> Game 7-0",))
        self.assertEqual(frames[3], tuple((">" if i == 0 else " ") + f" System {i}" for i in range(6)))
        self.assertEqual(frames[11], tuple((">" if i == 7 else " ") + f" Game 0-{i}" for i in range(2, 8)))
        self.assertEqual(frames[12], tuple((">" if i == 0 else " ") + f" Game 0-{i}" for i in range(6)))
        self.assertEqual(frames[13], frames[11])
        preview = frames[14]
        self.assertIn("PREVIEW ONLY - NO LAUNCH", preview)
        self.assertIn("Game 0-7 (System 0)", preview)
        self.assertEqual("".join(preview[2:]), json.dumps(self.command[:-1] + [str(self.folder / "absent.bin")]))
        self.assertEqual(frames[15], preview)  # A cannot confirm/launch.
        self.assertEqual(frames[18], frames[11])  # B restores the selected visible game.
        self.assertEqual(frames[19], frames[3])
        self.assertEqual(frames[20], ("> Game 0-0", *[f"  Game 0-{i}" for i in range(1, 6)]))

    def preference_path(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        return Path(temporary.name) / "favorites.json"

    def test_favorite_toggle_persists_reopens_and_keyboard_unmarks(self):
        from retrostation.favorites import load_favorites
        path = self.preference_path()
        _, frames = self.window(12, 14, favorites=path)
        self.assertIn("> Game 0-0 [*]", frames[-1])
        self.assertEqual(load_favorites(path, self.catalog), {"g0_0"})
        _, frames = self.window(12, favorites=path)
        self.assertIn("> Game 0-0 [*]", frames[-1])
        self.window(favorites=path, events=[
            SimpleNamespace(type=FakePygame.CONTROLLERBUTTONDOWN, button=12), key("f")])
        self.assertEqual(load_favorites(path, self.catalog), set())

    def test_favorites_filter_combines_with_existing_filters_and_can_be_cleared(self):
        from retrostation.favorites import toggle_favorite
        path = self.preference_path()
        for identifier in ("g0_0", "g2_0"):
            toggle_favorite(path, self.catalog, identifier)
        state, _ = self.window(favorites=path, search="Game", system="s2", events=[key("F3")])
        self.assertEqual(tuple(game.identifier for game in state.games), ("g2_0",))
        state, _ = self.window(15, favorites=path)
        self.assertEqual(tuple(game.identifier for game in state.games), ("g0_0", "g2_0"))
        state, _ = self.window(15, 15, favorites=path)
        self.assertEqual(len(state.games), 15)

    def test_removing_last_visible_favorite_restores_regular_results(self):
        from retrostation.favorites import toggle_favorite, load_favorites
        path = self.preference_path()
        toggle_favorite(path, self.catalog, "g0_0")
        state, frames = self.window(15, 12, 14, favorites=path)
        self.assertEqual(len(state.games), 15)
        self.assertEqual(load_favorites(path, self.catalog), set())
        self.assertIn("No favorites match. Showing all matches.", frames[-1])
        state, frames = self.window(15, favorites=path)
        self.assertEqual(len(state.games), 15)
        self.assertIn("No favorites match. View unchanged.", frames[-1])

    def test_failed_favorite_save_keeps_visible_and_stored_state(self):
        from unittest.mock import patch
        from retrostation.favorites import toggle_favorite, load_favorites
        path = self.preference_path()
        toggle_favorite(path, self.catalog, "g0_0")
        original = path.read_bytes()
        with patch("retrostation.favorites.os.replace", side_effect=OSError("synthetic full disk")):
            _, frames = self.window(12, 14, favorites=path)
        self.assertIn("> Game 0-0 [*]", frames[-1])
        self.assertIn("Cannot save favorites; previous state kept.", frames[-1])
        self.assertEqual(path.read_bytes(), original)
        self.assertEqual(load_favorites(path, self.catalog), {"g0_0"})
        self.assertEqual(set(path.parent.iterdir()), {path})

    def test_favorites_opt_in_and_preflight_protect_metadata_and_games(self):
        from retrostation.pygame_catalog_browser import run_browser_window
        from retrostation.profiles import ConfigError
        _, frames = self.window(12, 14, 15)
        self.assertIn("Favorites disabled; use --favorites FILE.", frames[-1])
        for path in (self.config, self.catalog, self.game):
            with self.subTest(path=path):
                pygame = FakePygame()
                with self.assertRaisesRegex(ConfigError, "separate"):
                    run_browser_window(self.config, self.catalog, pygame,
                                       FakeControllers(pygame.calls), favorites=path)
                self.assertEqual(pygame.calls, [])
                self.unchanged()
        path = self.preference_path()
        path.write_bytes(b"not JSON")
        pygame = FakePygame()
        with self.assertRaises(ConfigError):
            run_browser_window(self.config, self.catalog, pygame,
                               FakeControllers(pygame.calls), favorites=path)
        self.assertEqual(pygame.calls, [])
        self.assertEqual(path.read_bytes(), b"not JSON")

    def test_keyboard_edits_unicode_title_and_applies_without_restart(self):
        self.catalog.write_text(self.catalog.read_text(encoding="utf-8").replace("Game 0-0", "Straße"),
                                encoding="utf-8")
        self.before["catalog.toml"] = self.catalog.read_bytes()
        pygame = FakePygame()
        state, frames = self.window(pygame=pygame, events=[
            key("F2"), text("STRASSE!"), key("BACKSPACE"), key("RETURN")])
        self.assertEqual(tuple(game.identifier for game in state.games), ("g0_0",))
        self.assertEqual((state.screen, state.system_index, state.game_index), ("systems", 0, 0))
        self.assertIn("Title: STRASSE", frames[2])
        self.assertEqual(pygame.calls.count("pygame.init"), 1)
        self.assertEqual(pygame.text_calls, ["start", "stop"])
        self.assertIn("F2", pygame.captions[-1])
        self.assertIn("STRASSE", pygame.captions[-1])

    def test_keyboard_system_filter_combines_with_title_and_wraps(self):
        pygame = FakePygame()
        state, frames = self.window(pygame=pygame, search="Game 7", events=[
            key("F2"), text("Game 7"), key("LEFT"), key("RETURN")])
        self.assertEqual(tuple(game.identifier for game in state.games), ("g7_0",))
        self.assertEqual(tuple(profile.identifier for profile in state.systems), ("s7",))
        self.assertIn("System: System 7", frames[2])
        state, _ = self.window(system="s7", events=[key("F2"), key("RIGHT"), key("RETURN")])
        self.assertEqual(len(state.games), 15)

    def test_keyboard_clear_restores_entire_catalog_in_same_window(self):
        state, frames = self.window(search="Game 0", system="s0", events=[
            key("F2"), key("DELETE"), key("RETURN")])
        self.assertEqual(len(state.games), 15)
        self.assertEqual(len(state.systems), 8)
        self.assertIn("Title: ", frames[1])
        self.assertIn("System: All systems", frames[1])

    def test_keyboard_cancel_preserves_preview_and_applied_filters(self):
        controller = lambda button: SimpleNamespace(type=FakePygame.CONTROLLERBUTTONDOWN, button=button)
        for cancel in (key("ESCAPE"), controller(13)):
            with self.subTest(cancel=cancel):
                pygame = FakePygame()
                state, frames = self.window(pygame=pygame, search="Game 0", system="s0", events=[
                    controller(12), controller(11), controller(12),
                    key("F2"), key("DELETE"), text("not a title"), cancel])
                self.assertEqual((state.screen, state.game_index), ("preview", 1))
                self.assertEqual(len(state.games), 8)
                self.assertEqual(frames[2], frames[-1])
                self.assertEqual(pygame.text_calls, ["start", "stop"])

    def test_keyboard_no_match_is_recoverable_without_mutation_or_launch(self):
        pygame = FakePygame()
        state, frames = self.window(pygame=pygame, events=[
            key("F2"), text(".*"), key("RETURN"), key("DELETE"), key("RETURN")])
        self.assertIn("No matches. Edit or Delete to clear.", frames[2])
        self.assertEqual(len(state.games), 15)
        self.assertEqual(pygame.text_calls, ["start", "stop"])
        # Closing the window while editing must also release text input.
        pygame = FakePygame()
        self.window(pygame=pygame, events=[key("F2"), text("unfinished")])
        self.assertEqual(pygame.text_calls, ["start", "stop"])

    def virtual_keys(self, *labels):
        rows = (tuple("ABCDEFGHIJ"), tuple("KLMNÑOPQR S".replace(" ", "")),
                tuple("TUVWXYZ012"), tuple("3456789"),
                ("Space", "Erase", "Clear", "Apply", "Cancel"))
        events = []
        row = column = 0
        for label in labels:
            target_row, target_column = next((r, c) for r, keys in enumerate(rows)
                                              for c, value in enumerate(keys) if value == label)
            events += [SimpleNamespace(type=2, button=17)] * column
            events += [SimpleNamespace(type=2, button=11)] * ((target_row - row) % len(rows))
            events += [SimpleNamespace(type=2, button=18)] * target_column
            events.append(SimpleNamespace(type=2, button=12))
            row, column = target_row, target_column
        return events

    def test_new_editor_sessions_start_empty_without_changing_applied_view_on_cancel(self):
        controller = lambda button: SimpleNamespace(type=FakePygame.CONTROLLERBUTTONDOWN, button=button)
        pygame = FakePygame()
        state, frames = self.window(pygame=pygame, events=[
            controller(16), text("Game 0"), *self.virtual_keys("Apply"),
            controller(12), controller(11), controller(12),
            controller(16), text("unmatched"), controller(13),
            key("F2"), text("draft"), controller(16), controller(13)])
        self.assertEqual(tuple(game.identifier for game in state.games), tuple(f"g0_{j}" for j in range(8)))
        self.assertEqual((state.screen, state.system_index, state.game_index), ("preview", 0, 1))
        self.assertEqual(frames[12], frames[15])
        self.assertEqual(frames[12], frames[-1])
        self.assertIn("Title: Game 0", pygame.captions[-1])
        self.assertIn("Title: ", frames[13])
        self.assertNotIn("Title: Game 0", frames[13])
        self.assertIn("Title: ", frames[16])
        self.assertNotIn("Title: Game 0", frames[16])
        self.assertIn("Title: draft", frames[18])  # Start keeps an active F2 draft.
        self.assertEqual(pygame.text_calls, ["start", "stop", "start", "stop", "start", "stop"])

    def test_playstation_labels_match_unchanged_controller_actions(self):
        from retrostation.favorites import load_favorites
        path = self.preference_path()
        class OutlinePygame(FakePygame):
            def __init__(self):
                super().__init__()
                self.outlines = []
                self.text_positions = []
                original_blit = self.screen.blit

                def blit(text, position):
                    self.text_positions.append((len(self.screen.frames), text, position))
                    original_blit(text, position)

                self.screen.blit = blit
                self.draw = SimpleNamespace(lines=lambda surface, color, closed, points, width:
                                            self.outlines.append((len(self.screen.frames), surface, color,
                                                                  closed, tuple(points), width)))

        pygame = OutlinePygame()
        state, frames = self.window(pygame=pygame, favorites=path, events=[
            SimpleNamespace(type=2, button=12), SimpleNamespace(type=2, button=14),
            SimpleNamespace(type=2, button=15), SimpleNamespace(type=2, button=15),
            SimpleNamespace(type=2, button=16), text("Game 0-0z"),
            SimpleNamespace(type=2, button=14), SimpleNamespace(type=2, button=15),
            *self.virtual_keys("Apply")])
        self.assertIn("Square/F: mark", pygame.captions[-1])
        self.assertIn("Triangle/F3: All games", pygame.captions[-1])
        keyboard_frames = [i for i, frame in enumerate(frames) if "FILTERS - PREVIEW ONLY" in frame]
        self.assertTrue(keyboard_frames)
        self.assertTrue(all("Square" not in line and "Triangle" not in line
                            for i in keyboard_frames for line in frames[i]))
        for i in keyboard_frames:
            shapes = [(surface, color, closed, points, width)
                      for frame, surface, color, closed, points, width in pygame.outlines if frame == i]
            self.assertEqual(len(shapes), 2)
            square, triangle = shapes
            self.assertTrue(all(surface is pygame.screen and color == (240, 240, 240)
                                and closed and width > 0 for surface, color, closed, _, width in shapes))
            self.assertEqual(len(square[3]), 4)
            self.assertEqual(len({x for x, _ in square[3]}), 2)
            self.assertEqual(len({y for _, y in square[3]}), 2)
            self.assertEqual(len(triangle[3]), 3)
            self.assertEqual(len({y for _, y in triangle[3]}), 2)
            self.assertEqual(len({x for x, _ in triangle[3]}), 3)
            self.assertTrue(all(24 <= x < 616 and 100 <= y < 128
                                for _, _, _, points, _ in shapes for x, y in points))
            hint = [(text, pos) for frame, text, pos in pygame.text_positions
                    if frame == i and text in ("D-pad: move; X: key; O: cancel; ", ": erase; ", ": system")]
            self.assertEqual([text for text, _ in hint],
                             ["D-pad: move; X: key; O: cancel; ", ": erase; ", ": system"])
            self.assertLess(hint[0][1][0], square[3][0][0])
            self.assertLess(max(x for x, _ in square[3]), hint[1][1][0])
            self.assertLess(hint[1][1][0], triangle[3][0][0])
            self.assertLess(max(x for x, _ in triangle[3]), hint[2][1][0])
        self.assertEqual(load_favorites(path, self.catalog), {"g0_0"})
        self.assertEqual(tuple(game.identifier for game in state.games), ("g0_0",))
        self.assertEqual(pygame.text_calls, ["start", "stop"])

    def test_controller_keyboard_characters_actions_and_no_match_recovery(self):
        characters = "ABCDEFGHIJKLMNÑOPQRSTUVWXYZ0123456789"
        pygame = FakePygame()
        events = [SimpleNamespace(type=2, button=16)] + self.virtual_keys(
            *characters, "Space", "Erase", "Apply", "Clear", "Apply")
        state, frames = self.window(pygame=pygame, events=events)
        self.assertTrue(any("Title: " + characters + " " in frame for frame in frames))
        self.assertTrue(any("Title: " + characters in frame and
                            "No matches. Edit or Clear to reset." in frame for frame in frames))
        self.assertEqual(len(state.games), 15)
        self.assertEqual(pygame.text_calls, ["start", "stop"])

    def test_controller_keyboard_shares_physical_draft_and_system_filter(self):
        pygame = FakePygame()
        events = [SimpleNamespace(type=2, button=16), text("Game z"),
                  SimpleNamespace(type=2, button=14)]
        events += self.virtual_keys("2", "Apply")
        # Y changes the system inside the editor, not the favorites view.
        events[-1:-1] = [SimpleNamespace(type=2, button=15)] * 3
        state, _ = self.window(pygame=pygame, events=events)
        self.assertEqual(tuple(game.identifier for game in state.games), ("g2_0",))
        self.assertEqual(pygame.text_calls, ["start", "stop"])

    def test_controller_keyboard_cancel_wrap_and_cleanup_preserve_preview(self):
        for cancel in ([SimpleNamespace(type=2, button=13)],
                       [SimpleNamespace(type=2, button=17), SimpleNamespace(type=2, button=10),
                        SimpleNamespace(type=2, button=12)]):
            pygame = FakePygame()
            state, frames = self.window(pygame=pygame, events=[
                SimpleNamespace(type=2, button=12), SimpleNamespace(type=2, button=11),
                SimpleNamespace(type=2, button=12), SimpleNamespace(type=2, button=16),
                text("unmatched"), *cancel])
            self.assertEqual((state.screen, state.game_index), ("preview", 1))
            self.assertEqual(frames[2], frames[-1])
            self.assertEqual(pygame.text_calls, ["start", "stop"])
        pygame = FakePygame()
        self.window(pygame=pygame, events=[key("F2"), SimpleNamespace(type=2, button=16)])
        self.assertEqual(pygame.text_calls, ["start", "stop"])

    def test_accent_insensitive_search_at_startup_and_in_shared_editor(self):
        self.catalog.write_text(self.catalog.read_text(encoding="utf-8").replace(
            "Game 0-0", "Poke\u0301mon Ñ"), encoding="utf-8")
        self.before["catalog.toml"] = self.catalog.read_bytes()
        state, _ = self.window(search="POKEMON N")
        self.assertEqual(tuple(game.identifier for game in state.games), ("g0_0",))
        state, _ = self.window(events=[SimpleNamespace(type=2, button=16), text("pokémon ñ"),
                                      *self.virtual_keys("Apply")])
        self.assertEqual(tuple(game.identifier for game in state.games), ("g0_0",))

    def test_title_search_is_literal_casefolded_and_keeps_catalog_order(self):
        state, frames = self.window(12, search="gAME 0-")
        self.assertEqual(tuple(game.identifier for game in state.games), tuple(f"g0_{j}" for j in range(8)))
        self.assertEqual(frames[0], ("> Game 0-0", *[f"  Game 0-{j}" for j in range(1, 6)]))
        state, _ = self.window(search="")
        self.assertEqual(len(state.games), 15)

    def test_system_filter_and_search_combine_before_navigation(self):
        state, frames = self.window(12, 12, 13, 13, system="s2", search="GAME")
        self.assertEqual(tuple(game.identifier for game in state.games), ("g2_0",))
        self.assertEqual((state.screen, state.system_index, state.game_index), ("systems", 0, 0))
        self.assertEqual(frames[0], ("> Game 2-0",))
        self.assertIn("Game 2-0 (System 2)", frames[1])
        self.assertEqual(frames[-1], ("> System 2",))

    def test_filter_errors_do_not_initialize_pygame_or_change_data(self):
        from retrostation.pygame_catalog_browser import run_browser_window
        from retrostation.profiles import ConfigError
        for filters, message in (({"system": "S2"}, "Unknown system: S2"),
                                 ({"search": ".*"}, "No games match the browser filters"),
                                 ({"system": "s2", "search": "Game 0"}, "No games match the browser filters")):
            with self.subTest(filters=filters):
                pygame = FakePygame()
                with self.assertRaisesRegex(ConfigError, message):
                    run_browser_window(self.config, self.catalog, pygame,
                                       FakeControllers(pygame.calls), **filters)
                self.assertEqual(pygame.calls, [])
                self.unchanged()
        original = self.catalog.read_bytes()
        invalid = original + b'[[games]]\nid="bad"\ntitle="Bad"\nsystem="unknown"\npath="x"\n'
        self.catalog.write_bytes(invalid)
        pygame = FakePygame()
        with self.assertRaisesRegex(ConfigError, "Unknown system: unknown"):
            run_browser_window(self.config, self.catalog, pygame, FakeControllers(pygame.calls), system="s2")
        self.assertEqual(pygame.calls, [])
        self.assertEqual(self.catalog.read_bytes(), invalid)
        self.catalog.write_bytes(original)
        self.unchanged()

    def test_filter_cli_validation_and_forwarding(self):
        from unittest.mock import patch
        from retrostation.pygame_catalog_browser import main
        valid = ["browser", "--window", "--config", str(self.config), "--catalog", str(self.catalog)]
        with patch.object(sys, "argv", valid + ["--search", "Game", "--system", "s2"]), \
                patch("retrostation.pygame_catalog_browser.run_browser_window") as window:
            self.assertEqual(main(), 0)
        window.assert_called_once_with(self.config, self.catalog, search="Game", system="s2", favorites=None,
                                       covers=None)
        preferences = self.preference_path()
        with patch.object(sys, "argv", valid + ["--favorites", str(preferences)]), \
                patch("retrostation.pygame_catalog_browser.run_browser_window") as window:
            self.assertEqual(main(), 0)
        window.assert_called_once_with(self.config, self.catalog, search=None, system=None, favorites=preferences,
                                       covers=None)
        covers, before = self.cover_fixture({"g0_0.png": (20, 20)})
        with patch.object(sys, "argv", valid + ["--covers", str(covers)]), \
                patch("retrostation.pygame_catalog_browser.run_browser_window") as window:
            self.assertEqual(main(), 0)
        window.assert_called_once_with(self.config, self.catalog, search=None, system=None, favorites=None,
                                       covers=covers)
        self.assertEqual((covers / "g0_0.png").read_bytes(), before["g0_0.png"])
        self.assertFalse(preferences.exists())
        help_result = subprocess.run(
            [sys.executable, "-B", "-m", "retrostation.pygame_catalog_browser", "--help"],
            env=dict(os.environ, PYTHONPATH=str(ROOT / "src")),
            capture_output=True, text=True, check=False)
        self.assertEqual((help_result.returncode, help_result.stderr), (0, ""))
        for hint in ("F2 edits filters", "new editor starts with an empty title", "Delete clears both filters",
                     "Circle (O) cancels", "--favorites FILE", "Square/F marks a game",
                     "Triangle/F3 toggles the favorites view", "--covers DIR", "No cover"):
            self.assertIn(hint, " ".join(help_result.stdout.split()))
        env = dict(os.environ, PYTHONPATH=str(ROOT / "src"), PYTHONDONTWRITEBYTECODE="1")
        cases = ((["--covers", str(covers), "--covers", str(covers)],
                  "--covers must be provided at most once"),
                 (["--covers", str(self.folder / "absent")],
                  "Covers must be an existing directory"),
                 (["--favorites", str(preferences), "--favorites", str(preferences)],
                  "--favorites must be provided at most once"),
                 (["--favorites", str(self.catalog)],
                  "Favorites must use a separate file from profiles, catalog and games"),
                 (["--search", "x", "--search", "y"], "--search must be provided at most once"),
                 (["--system", "s0", "--system", "s2"], "--system must be provided at most once"),
                 (["--system", "S2"], "Unknown system: S2"),
                 (["--search", ".*"], "No games match the browser filters"),
                 (["--search", "Game", "--system", "s2"],
                  "pygame-ce is required for --window; use the authorized isolated environment"))
        for flags, message in cases:
            with self.subTest(flags=flags):
                result = subprocess.run([sys.executable, "-S", "-B", "-m", "retrostation.pygame_catalog_browser",
                                         *valid[1:], *flags], cwd=self.folder, env=env,
                                        capture_output=True, text=True, check=False)
                self.assertEqual((result.returncode, result.stdout), (2, ""))
                self.assertTrue(result.stderr.endswith("error: " + message + "\n"), result.stderr)
                self.unchanged()

    def test_missing_command_is_controlled_preview_and_b_returns(self):
        state, frames = self.window(11, 12, 12, 12, 13)
        self.assertEqual((state.screen, state.system_index, state.game_index), ("games", 1, 0))
        self.assertEqual(frames[3], frames[2])
        self.assertIn("PREVIEW ONLY - NO LAUNCH", frames[2])
        self.assertIn("Game 1-0 (System 1)", frames[2])
        self.assertIn("Preview unavailable: No launch command for system: s1", frames[2])
        self.assertEqual(frames[-1], ("> Game 1-0",))

    def test_long_json_wrap_uses_font_width_and_scrolls_all_content(self):
        from retrostation.pygame_catalog_browser import run_browser_window
        long_token = "abcdefgh" * 170
        self.command.insert(1, long_token)
        self.config.write_text(self.config.read_text(encoding="utf-8").replace(
            json.dumps([sys.executable, "-c", self.command[3], "{game}"]), json.dumps(self.command)), encoding="utf-8")
        self.before["profiles.toml"] = self.config.read_bytes()
        pygame = FakePygame()
        pygame.font = SimpleNamespace(Font=lambda family, size: SimpleNamespace(
            render=lambda text, antialias, color: text,
            size=lambda text: (len(text) * 9, 36)))
        pygame.batches = [[SimpleNamespace(type=pygame.CONTROLLERBUTTONDOWN, button=b)]
                          for b in (12, 12, *([11] * 60), 13)] + [[SimpleNamespace(type=pygame.QUIT)]]
        state = run_browser_window(self.config, self.catalog, pygame, FakeControllers(pygame.calls))
        self.unchanged()
        frames = pygame.screen.frames
        self.assertEqual((state.screen, state.game_index), ("games", 0))
        previews = frames[1:62]
        self.assertTrue(all("PREVIEW ONLY - NO LAUNCH" in frame and "Game 0-0 (System 0)" in frame
                            for frame in previews))
        self.assertTrue(all(len(line) * 9 <= 592 for frame in previews for line in frame[2:]))
        expected = json.dumps(self.command[:-1] + [str(self.game)])
        wrapped = [line for frame in previews for line in frame if "abcdefgh" in line]
        self.assertTrue(wrapped)
        # Every JSON segment is accessible by D-pad, including the last argument after the long token.
        self.assertIn(expected[:40], "".join(previews[0][2:]))
        self.assertTrue(any(json.dumps(str(self.game))[1:-1] in "".join(frame[2:]) for frame in previews))
        self.assertEqual(frames[-1][0], "> Game 0-0")

    def test_validation_before_pygame_and_cleanup_on_exception(self):
        from retrostation.pygame_catalog_browser import run_browser_window
        from retrostation.profiles import ConfigError
        for text, error in (("", "Catalog requires at least one game"),
                            ('[[games]]\nid="x"\ntitle="X"\nsystem="bad"\npath="x"\n', "Unknown system: bad")):
            with self.subTest(error=error):
                self.catalog.write_text(text, encoding="utf-8")
                pygame = FakePygame()
                with self.assertRaisesRegex(ConfigError, error):
                    run_browser_window(self.config, self.catalog, pygame, FakeControllers(pygame.calls))
                self.assertEqual(pygame.calls, [])
        self.catalog.write_bytes(self.before["catalog.toml"])
        pygame = FakePygame()
        pygame.event = SimpleNamespace(get=lambda: (_ for _ in ()).throw(RuntimeError("synthetic failure")))
        with self.assertRaisesRegex(RuntimeError, "synthetic failure"):
            run_browser_window(self.config, self.catalog, pygame, FakeControllers(pygame.calls))
        self.assertEqual(pygame.calls[-3:], ["controller.close", "controller.quit", "pygame.quit"])
        self.unchanged()

    def test_cli_rejects_flags_invalid_data_and_missing_pygame(self):
        env = dict(os.environ, PYTHONPATH=str(ROOT / "src"), PYTHONDONTWRITEBYTECODE="1")
        base = [sys.executable, "-S", "-B", "-m", "retrostation.pygame_catalog_browser"]
        valid = ("--window", "--config", str(self.config), "--catalog", str(self.catalog))
        cases = (((), "--window, --config and --catalog must be provided exactly once"),
                 (("--window", "--config", str(self.config)), "--window, --config and --catalog must be provided exactly once"),
                 (valid + ("--window",), "--window, --config and --catalog must be provided exactly once"),
                 (valid + ("--config", str(self.config)), "--window, --config and --catalog must be provided exactly once"),
                 (valid + ("--catalog", str(self.catalog)), "--window, --config and --catalog must be provided exactly once"),
                 (valid + ("--game", str(self.game)), "unrecognized arguments: --game"),
                 (valid + ("--confirm",), "unrecognized arguments: --confirm"),
                 (("--window", "--config", str(self.config), "--catalog", str(self.folder / "missing.toml")), "Cannot read catalog:"),
                 (valid, "pygame-ce is required for --window; use the authorized isolated environment"))
        for flags, message in cases:
            with self.subTest(flags=flags):
                result = subprocess.run([*base, *flags], cwd=self.folder, env=env,
                                        capture_output=True, text=True, check=False)
                self.assertEqual((result.returncode, result.stdout), (2, ""))
                self.assertIn("error: " + message, result.stderr)
                self.unchanged()


if __name__ == "__main__":
    unittest.main()
