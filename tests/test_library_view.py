"""Game-free public rendering contract with deterministic pygame stand-ins."""

from dataclasses import replace
from pathlib import Path
import unittest

from retrostation.catalog import Game
from retrostation.library_state import advance_library, initial_library_state
from retrostation.profiles import SystemProfile
from retrostation.library_view import calculate_layout, render_library, visible_window


class Font:
    def __init__(self, size=12):
        self.height = size

    def size(self, text):
        return (len(text) * 6, self.height)

    def get_height(self):
        return self.height

    def render(self, text, antialias, color):
        return Text(text, self.size(text))


class Text:
    def __init__(self, value, size):
        self.value = value
        self.dimensions = size

    def get_size(self):
        return self.dimensions


class Surface:
    def __init__(self, size):
        self.size = size
        self.blits = []
        self.rects = []
        self.lines = []

    def get_size(self):
        return self.size

    def fill(self, color):
        pass

    def blit(self, image, at):
        self.blits.append((image, at))


class Draw:
    @staticmethod
    def rect(surface, color, rect, width=0, border_radius=0):
        surface.rects.append((color, tuple(rect), width))

    @staticmethod
    def lines(surface, color, closed, points, width=1):
        surface.lines.append(tuple(points))


class Pygame:
    draw = Draw()


class ViewTests(unittest.TestCase):
    def setUp(self):
        self.profiles = tuple(SystemProfile(f"s{i}", f"Platform {i}", "Fixture",
                                            ("runner", "{game}") if i else None)
                              for i in range(12))
        self.games = tuple(Game(f"g{i}", "Long title " * 20 + str(i), f"s{i % 12}",
                                Path(f"/synthetic/{i}")) for i in range(40))
        self.fonts = {"title": Font(20), "body": Font(14), "small": Font(11)}

    def render(self, state, size=(1280, 720), **kwargs):
        surface = Surface(size)
        render_library(surface, state, Pygame(), fonts=self.fonts, **kwargs)
        return surface

    def assert_contained(self, surface, layout):
        w, h = surface.size
        def contains(box, x, y, width, height):
            bx, by, bw, bh = box
            return bx <= x and by <= y and x + width <= bx + bw and y + height <= by + bh
        for image, (x, y) in surface.blits:
            width, height = image.get_size()
            self.assertTrue(contains((0, 0, w, h), x, y, width, height), (image, x, y))
            if isinstance(image, Text) and image.value:
                # Header is a separate horizontal region; body text stays in one column.
                header = (layout.sidebar[2], 0, w - layout.sidebar[2], layout.list_panel[1])
                owner = next((box for box in (layout.sidebar, header, layout.list_panel,
                                              layout.details, layout.footer)
                              if contains(box, x, y, width, height)), None)
                self.assertIsNotNone(owner, (image.value, x, y))
        for _, box, _ in surface.rects:
            self.assertTrue(contains((0, 0, w, h), *box), box)
        for points in surface.lines:
            self.assertTrue(all(0 <= x < w and 0 <= y < h for x, y in points))

    def test_simultaneous_panels_focus_and_selected_context(self):
        state = initial_library_state(self.profiles, self.games)
        for screen in ("systems", "games", "preview"):
            current = replace(state, screen=screen, preview="[]")
            surface = self.render(current)
            text = [image.value for image, _ in surface.blits if isinstance(image, Text)]
            self.assertIn("All games", " ".join(text))
            self.assertIn("Selected game", text)
            self.assertIn("Preview only", " ".join(text))
            self.assertIn("Platform 0", " ".join(text))
            self.assertTrue(any("Long title" in line for line in text))
            self.assertTrue(any("FOCUS" in line for line in text))
            self.assert_contained(surface, calculate_layout(surface.size))
        self.assertEqual(state, initial_library_state(self.profiles, self.games))

    def test_selected_cover_contained_or_missing_and_no_image_calls(self):
        state = initial_library_state(self.profiles, self.games)
        for size in ((1280, 720), (640, 360)):
            layout = calculate_layout(size)
            thumb = Text("", layout.cover_target_size)
            surface = self.render(state, size, thumbnail=thumb)
            self.assertEqual(sum(image is thumb for image, _ in surface.blits), 1)
            self.assert_contained(surface, layout)
            missing = self.render(state, size)
            self.assertIn("No cover available", [im.value for im, _ in missing.blits
                                                  if isinstance(im, Text)])
            self.assert_contained(missing, layout)

    def test_tall_cover_keeps_compact_width_and_full_width_info(self):
        state = initial_library_state(self.profiles, self.games)
        before = state
        for size in ((1280, 720), (640, 360)):
            with self.subTest(size=size):
                layout = calculate_layout(size)
                dx, dy, dw, dh = layout.details
                inner = dw - 16
                cx, cy, cw, ch = layout.cover
                usable = dy + dh - (dy + 24)
                self.assertEqual(cw, round(inner * .8))
                self.assertLessEqual(abs(ch - usable / 2), 1)
                self.assertLessEqual(abs((dy + dh - cy - ch) - ch), 1)
                self.assertLessEqual(abs((cx - (dx + 8)) - (inner - cw) / 2), 1)
                self.assertEqual(cy, dy + 24)
                self.assertEqual(layout.cover_target_size, (cw - 4, ch - 4))
                self.assertEqual((layout.preview[0], layout.preview[2], layout.preview_text_width,
                                  layout.preview_rows), (dx + 8, inner, inner - 16, 4))
                self.assertGreaterEqual(layout.preview[1], cy + ch + (29 if size[1] == 360 else 52))
                for natural in ((100, 200), (200, 100)):
                    scale = min(layout.cover_target_size[0] / natural[0],
                                layout.cover_target_size[1] / natural[1])
                    thumb = Text("", (int(natural[0] * scale), int(natural[1] * scale)))
                    surface = self.render(state, size, thumbnail=thumb)
                    (image, (ix, iy)), = ((image, pos) for image, pos in surface.blits
                                         if image is thumb)
                    iw, ih = image.get_size()
                    self.assertLessEqual(cx + 2, ix)
                    self.assertLessEqual(cy + 2, iy)
                    self.assertLessEqual(ix + iw, cx + cw - 2)
                    self.assertLessEqual(iy + ih, cy + ch - 2)
                    details_title = [(im, x, y) for im, (x, y) in surface.blits
                                     if isinstance(im, Text) and im.value.startswith("Long title")
                                     and x >= dx]
                    (title, tx, ty), = details_title
                    self.assertEqual((tx, ty), (dx + 8, cy + ch + 4))
                    self.assertGreater(title.get_size()[0], cw)
                    self.assert_contained(surface, layout)
        self.assertEqual(state, before)

    def test_lower_half_keeps_four_full_argv_lines_and_status(self):
        base = initial_library_state(self.profiles, self.games)
        state = replace(base, screen="preview", preview_offset=2)
        lines = tuple(f"segment{i}" for i in range(8))
        for size in ((1280, 720), (640, 360)):
            with self.subTest(size=size):
                layout = calculate_layout(size)
                cx, cy, cw, ch = layout.cover
                px, py, pw, ph = layout.preview
                detail_bottom = layout.details[1] + layout.details[3]
                surface = self.render(state, size, preview_lines=lines,
                                      favorite_ids=frozenset({base.selected_game.identifier}),
                                      status="Filter active")
                info = [(image.value, x, y, *image.get_size())
                        for image, (x, y) in surface.blits if isinstance(image, Text)
                        and x >= layout.details[0] and y >= cy + ch]
                self.assertTrue(any(value.startswith("Long title") for value, *_ in info))
                self.assertTrue(any("Platform 0" in value for value, *_ in info))
                self.assertTrue(any(value == "Favorite" for value, *_ in info))
                self.assertTrue(any("Argv preview" in value for value, *_ in info))
                segments = [entry for entry in info if entry[0].startswith("segment")]
                self.assertEqual([entry[0] for entry in segments], list(lines[2:6]))
                (status,), = ((entry,) for entry in info if entry[0] == "Filter active")
                for value, x, y, w, h in info:
                    self.assertGreaterEqual(y, cy + ch)
                    self.assertLessEqual(y + h, detail_bottom)
                    self.assertLessEqual(x + w, layout.details[0] + layout.details[2])
                for _, x, y, w, h in segments:
                    self.assertGreaterEqual(x, px + 2)
                    self.assertGreaterEqual(y, py + 2)
                    self.assertLessEqual(x + w, px + pw - 2)
                    self.assertLessEqual(y + h, py + ph - 2)
                    self.assertLessEqual(y + h, status[2] - 2)
                self.assertLessEqual(py + ph, status[2] - 1)
                self.assertLessEqual(status[2] + status[4], layout.footer[1])
                self.assert_contained(surface, layout)
        self.assertEqual(state, replace(base, screen="preview", preview_offset=2))
        self.assertEqual(state.selected_game.title, base.selected_game.title)

    def test_long_rows_windows_and_metadata_with_favorites_cursor(self):
        for size in ((1280, 720), (640, 360)):
            layout = calculate_layout(size)
            state = replace(initial_library_state(self.profiles, self.games), screen="games",
                            all_games=True, game_index=39, sidebar_index=1)
            surface = self.render(state, size, favorite_ids=frozenset({"g39"}),
                                  favorites_view=True, filter_label="query", status="Filter active")
            text = [im.value for im, _ in surface.blits if isinstance(im, Text)]
            self.assertIn("40/40", " ".join(text))
            self.assertIn("Filter active", " ".join(text))
            self.assertIn("query", " ".join(text))
            self.assertIn("Favorites view", " ".join(text))
            self.assertIn("Favorite", " ".join(text))
            self.assertTrue(visible_window(40, 39, layout.list_rows).stop == 40)
            sidebar = replace(state, screen="systems", sidebar_index=13)
            self.assertEqual(visible_window(len(sidebar.sidebar_rows), 13,
                                            layout.sidebar_rows).stop, len(sidebar.sidebar_rows))
            self.assert_contained(surface, layout)
            self.assert_contained(self.render(sidebar, size), layout)

    def test_selected_long_title_reserves_focus_badge_at_both_sizes(self):
        state = replace(initial_library_state(self.profiles, self.games), screen="games")
        original = state.selected_game.title
        collisions = []
        for size in ((1280, 720), (640, 360)):
            layout = calculate_layout(size)
            surface = self.render(state, size)
            selected_y = layout.list_panel[1] + 46
            row_text = [(image, x, y) for image, (x, y) in surface.blits
                        if isinstance(image, Text) and selected_y <= y < selected_y + 12
                        and layout.list_panel[0] <= x < layout.details[0]]
            (title, tx, ty), = ((image, x, y) for image, x, y in row_text
                                if image.value.startswith("Long title"))
            (badge, bx, by), = ((image, x, y) for image, x, y in row_text
                                if image.value == "FOCUS")
            self.assertTrue(any(image.value == ">" for image, _, _ in row_text))
            self.assertTrue(original.startswith(title.value.rstrip("…")))
            self.assertLess(len(title.value), len(original))
            if tx + title.get_size()[0] > bx - 4:
                collisions.append(size)
            self.assert_contained(surface, layout)
        self.assertEqual(collisions, [], "Selected title paints into the FOCUS badge")
        self.assertEqual(state.selected_game.title, original)
        self.assertEqual(state, replace(initial_library_state(self.profiles, self.games), screen="games"))

    def test_preview_exact_four_wrapped_segments_and_offset(self):
        state = replace(initial_library_state(self.profiles, self.games), screen="preview",
                        preview_offset=2)
        lines = tuple(f"segment{i}" for i in range(8))
        for size in ((1280, 720), (640, 360)):
            layout = calculate_layout(size)
            self.assertEqual(layout.preview_rows, 4)
            self.assertGreaterEqual(layout.preview_text_width, Font().size("segment7")[0])
            surface = self.render(state, size, preview_lines=lines)
            text = [im.value for im, _ in surface.blits if isinstance(im, Text)]
            self.assertEqual([line for line in text if line.startswith("segment")], list(lines[2:6]))
            self.assert_contained(surface, layout)
            with self.assertRaises(ValueError):
                self.render(state, size, preview_lines=("ok", "ok", "x" * (layout.preview_text_width + 1)))


if __name__ == "__main__":
    unittest.main()
