"""Pure split-navigation contract; synthetic paths are never opened."""

import json
from pathlib import Path
import unittest

from retrostation.catalog import Game
from retrostation.library_state import advance_library, initial_library_state
from retrostation.profiles import ConfigError, SystemProfile


class LibraryStateTests(unittest.TestCase):
    def setUp(self):
        # Profile order differs from catalog order, and one profile has no matching title.
        self.profiles = (
            SystemProfile("empty", "Empty", "Fixture", ("unused", "{game}")),
            SystemProfile("nes", "NES", "Fixture", ("nes-run", "{game}")),
            SystemProfile("snes", "SNES", "Fixture"),
            SystemProfile("gb", "GB", "Fixture", ("gb-run", "--rom", "{game}")),
        )
        self.games = (
            Game("gb1", "Pocket one", "gb", Path("/synthetic/gb1")),
            Game("nes1", "Console one", "nes", Path("/synthetic/nes1")),
            Game("gb2", "Pocket two", "gb", Path("/synthetic/gb2")),
            Game("snes1", "Console two", "snes", Path("/synthetic/snes1")),
        )

    def state(self):
        return initial_library_state(self.profiles, self.games)

    def actions(self, state, *actions, preview_lines=0, visible_rows=4):
        for action in actions:
            state = advance_library(state, action, preview_lines, visible_rows=visible_rows)
        return state

    def test_initial_scope_uses_first_matching_system_and_rejects_empty_dataset(self):
        state = self.state()
        self.assertEqual((state.profiles, state.games), (self.profiles, self.games))
        self.assertEqual(tuple(profile.identifier for profile in state.systems), ("nes", "snes", "gb"))
        self.assertEqual(state.sidebar_rows, ("All games", "Favorites", "NES", "SNES", "GB"))
        self.assertEqual((state.screen, state.sidebar_index, state.system_index, state.game_index),
                         ("systems", 2, 0, 0))
        self.assertEqual((state.selected_profile.identifier, state.selected_game.identifier), ("nes", "nes1"))
        self.assertEqual(tuple(game.identifier for game in state.selected_games), ("nes1",))
        self.assertFalse(state.all_games)
        with self.assertRaisesRegex(ConfigError, "^Catalog requires at least one game$"):
            initial_library_state(self.profiles, ())
        # The model accepts the already-filtered subset, never restores excluded titles.
        subset = initial_library_state(self.profiles, (self.games[3],))
        self.assertEqual((subset.system_index, subset.selected_game.identifier, subset.sidebar_index),
                         (0, "snes1", 2))
        self.assertEqual(subset.sidebar_rows, ("All games", "Favorites", "SNES"))

    def test_focus_round_trip_retains_selected_title_and_sidebar_row(self):
        state = self.actions(self.state(), "right", "left", "select", "back")
        self.assertEqual((state.screen, state.sidebar_index, state.selected_game.identifier),
                         ("systems", 2, "nes1"))
        state = self.actions(state, "right", "right", "left")
        self.assertEqual((state.screen, state.sidebar_index, state.selected_game.identifier),
                         ("systems", 2, "nes1"))
        self.assertEqual(self.actions(state, "back"), state)

    def test_sidebar_switch_resets_title_but_focus_alone_preserves_context(self):
        state = self.actions(self.state(), "up")  # Favorites cursor: no view change.
        self.assertTrue(state.is_favorites_row)
        self.assertEqual((state.system_index, state.game_index, state.selected_game.identifier),
                         (0, 0, "nes1"))
        self.assertEqual(self.actions(state, "select"), state)  # Window handles the action later.
        self.assertEqual(self.actions(state, "right"), state)
        state = self.actions(state, "down", "down")  # Crossing NES to SNES.
        self.assertEqual((state.sidebar_index, state.system_index, state.selected_game.identifier),
                         (3, 1, "snes1"))
        state = self.actions(state, "down")
        self.assertEqual((state.system_index, state.game_index, state.selected_game.identifier),
                         (2, 0, "gb1"))
        second = Game("nes2", "Another title", "nes", Path("/synthetic/nes2"))
        state = initial_library_state(self.profiles, (self.games[1], second, self.games[3]))
        state = self.actions(state, "select", "down", "back", "down", "up")
        self.assertEqual((state.sidebar_index, state.game_index, state.selected_game.identifier),
                         (2, 0, "nes1"))  # Returning to NES resets, not per-system history.

    def test_sidebar_wrap_all_games_catalog_order_and_title_wrap(self):
        state = self.actions(self.state(), "up", "up")
        self.assertTrue(state.all_games)
        self.assertEqual(state.sidebar_index, 0)
        self.assertEqual(tuple(game.identifier for game in state.selected_games),
                         ("gb1", "nes1", "gb2", "snes1"))
        self.assertEqual((state.game_index, state.selected_profile.identifier), (0, "gb"))
        state = self.actions(state, "right", "up")
        self.assertEqual((state.game_index, state.selected_game.identifier, state.selected_profile.identifier),
                         (3, "snes1", "snes"))
        state = self.actions(state, "left", "down", "up")  # Favorites focus isn't a scope change.
        self.assertEqual((state.sidebar_index, state.game_index, state.selected_game.identifier),
                         (0, 3, "snes1"))
        state = self.actions(state, "right", "down", "left", "up")
        self.assertEqual((state.screen, state.sidebar_index, state.game_index), ("systems", 4, 0))
        self.assertEqual(state.selected_game.identifier, "gb1")
        state = self.actions(state, "down")  # Last sidebar row wraps to All games.
        self.assertEqual((state.sidebar_index, state.game_index, state.selected_game.identifier),
                         (0, 0, "gb1"))

    def test_preview_json_uses_actual_game_system_and_missing_command_fallback(self):
        state = self.actions(self.state(), "up", "up", "select", "down", "select")
        self.assertEqual((state.screen, state.game_index, state.preview_offset), ("preview", 1, 0))
        self.assertEqual(state.preview, json.dumps(("nes-run", str(self.games[1].path))))
        self.assertEqual(self.actions(state, "select", "right"), state)
        state = self.actions(state, "back", "down", "down", "select")
        self.assertEqual((state.screen, state.game_index, state.selected_profile.identifier),
                         ("preview", 3, "snes"))
        self.assertEqual(state.preview, "Preview unavailable: No launch command for system: snes")

    def test_preview_scroll_bounds_and_back_keeps_game(self):
        state = self.actions(self.state(), "select", "select")
        self.assertEqual((state.screen, state.preview_offset), ("preview", 0))
        state = self.actions(state, "up", "down", preview_lines=8)
        self.assertEqual(state.preview_offset, 1)
        for _ in range(10):
            state = advance_library(state, "down", 8)
        self.assertEqual(state.preview_offset, 4)
        state = self.actions(state, "up", visible_rows=2, preview_lines=3)
        self.assertEqual(state.preview_offset, 1)
        state = self.actions(state, "left")
        self.assertEqual((state.screen, state.game_index, state.selected_game.identifier),
                         ("games", 0, "nes1"))
        self.assertEqual(self.actions(state, "down").game_index, 0)  # Single-title wrap.


if __name__ == "__main__":
    unittest.main()
