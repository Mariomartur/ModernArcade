"""Stateless pygame library paint. The caller owns input, wrapping and image I/O.

``calculate_layout`` is also the window's cover/argv sizing contract. Rectangles
are (x, y, width, height); all dimensions refer to the current surface pixels.
No pygame import occurs until the caller supplies its module to render_library.
"""

from dataclasses import dataclass

from .library_state import LibraryState


@dataclass(frozen=True)
class LibraryLayout:
    sidebar: tuple[int, int, int, int]
    list_panel: tuple[int, int, int, int]
    details: tuple[int, int, int, int]
    footer: tuple[int, int, int, int]
    cover: tuple[int, int, int, int]
    preview: tuple[int, int, int, int]
    cover_target_size: tuple[int, int]
    preview_text_width: int
    preview_rows: int
    sidebar_rows: int
    list_rows: int
    sidebar_row_height: int
    list_row_height: int


def calculate_layout(size: tuple[int, int]) -> LibraryLayout:
    """Geometry for >=640x360; caller scales covers to cover_target_size."""
    width, height = size
    if width < 640 or height < 360:
        raise ValueError("Library viewport requires at least 640x360")
    compact = width < 800 or height < 480
    margin = 8 if compact else 20
    side_width = 140 if compact else 220
    gap = 8 if compact else 20
    footer_y = height - (50 if compact else 54)
    top = 56 if compact else 86
    side = (0, 0, side_width, footer_y)
    remaining = width - side_width - 2 * gap - margin
    list_width = int(remaining * (0.46 if compact else 0.51))
    listing = (side_width + gap, top, list_width, footer_y - top - margin)
    detail = (listing[0] + list_width + gap, top,
              remaining - list_width, footer_y - top - margin)
    inner_x, inner_width = detail[0] + 8, detail[2] - 16
    cover_width = round(inner_width * 0.8)
    cover_y = top + 24  # Below the details heading.
    detail_bottom = detail[1] + detail[3]
    cover_height = round((detail_bottom - cover_y) / 2)
    cover = (inner_x + (inner_width - cover_width) // 2, cover_y,
             cover_width, cover_height)
    preview_y = cover_y + cover_height + (29 if compact else 52)
    preview = (inner_x, preview_y, inner_width,
               max(0, detail_bottom - 14 - preview_y))  # Keep the status line below.
    side_row = 20 if compact else 34
    list_row = 30 if compact else 55
    return LibraryLayout(side, listing, detail, (0, footer_y, width, height - footer_y),
                         cover, preview, (cover[2] - 4, cover[3] - 4),
                         preview[2] - 16, 4,
                         max(1, (footer_y - 74) // side_row),
                         max(1, (listing[3] - 46) // list_row), side_row, list_row)


def visible_window(total: int, selected: int, capacity: int) -> range:
    """Keep the cursor on screen without changing model order or selection."""
    start = min(max(0, selected - capacity + 1), max(0, total - capacity))
    return range(start, min(total, start + capacity))


_BG = (16, 23, 34)
_SIDE = (23, 33, 45)
_CARD = (28, 42, 56)
_ACTIVE = (43, 70, 80)
_INK = (245, 247, 250)
_MUTED = (200, 215, 228)
_MINT = (157, 224, 193)
_EDGE = (112, 135, 154)


def _text(surface, font, value: str, x: int, y: int, width: int, color=_INK):
    """Fit variable names in their column; never use for caller-wrapped argv."""
    if width <= 0:
        return
    if font.size(value)[0] > width:
        suffix = "…"
        while value and font.size(value + suffix)[0] > width:
            value = value[:-1]
        value = value + suffix if font.size(value + suffix)[0] <= width else ""
    if value:
        surface.blit(font.render(value, True, color), (x, y))


def render_library(surface, state: LibraryState, pygame, *, fonts=None, thumbnail=None,
                   preview_lines: tuple[str, ...] = (), favorite_ids=frozenset(),
                   favorites_view: bool = False, filter_label: str = "", status: str = "") -> LibraryLayout:
    """Paint a frame without mutating state or decoding/scaling a cover.

    ``thumbnail`` is an already-normalized, scaled Surface for selected_game;
    pass None for missing covers. ``preview_lines`` must be wrapped to
    layout.preview_text_width using the supplied small font before rendering.
    """
    layout = calculate_layout(surface.get_size())
    compact = surface.get_size()[0] < 800 or surface.get_size()[1] < 480
    if fonts is None:
        fonts = {role: pygame.font.Font(None, size) for role, size in
                 (("title", 22 if compact else 32), ("body", 15 if compact else 19),
                  ("small", 12 if compact else 15))}
    title, body, small = fonts["title"], fonts["body"], fonts["small"]
    draw = pygame.draw
    surface.fill(_BG)
    side, listing, detail, footer, cover, preview = (layout.sidebar, layout.list_panel,
                                                       layout.details, layout.footer,
                                                       layout.cover, layout.preview)
    draw.rect(surface, _SIDE, side)
    _text(surface, body, "RETROSTATION", 8, 8, side[2] - 16, _MINT)
    _text(surface, title, "Choose a game", listing[0], 8, listing[2] + 8)
    heading = "Favorites view" if favorites_view else "All games" if state.all_games else state.systems[state.system_index].name
    _text(surface, small, heading, listing[0], 32 if compact else 48, listing[2], _MUTED)
    # The sidebar's cursor is distinct from the active game scope: Favorites is an action.
    scope_row = 0 if state.all_games else state.system_index + 2
    sidebar_window = visible_window(len(state.sidebar_rows), state.sidebar_index, layout.sidebar_rows)
    for index in sidebar_window:
        y = 70 + (index - sidebar_window.start) * layout.sidebar_row_height
        row = (4, y, side[2] - 8, layout.sidebar_row_height - 2)
        if index == scope_row:
            draw.rect(surface, _ACTIVE, row, border_radius=4)
        if state.screen == "systems" and index == state.sidebar_index:
            draw.rect(surface, _MINT, row, width=2, border_radius=4)
        count = (len(state.games) if index == 0 else
                 sum(game.identifier in favorite_ids for game in state.games) if index == 1 else
                 sum(game.system == state.systems[index - 2].identifier for game in state.games))
        label = f"{state.sidebar_rows[index]} · {count}"
        _text(surface, small, label, 8, y + 2, side[2] - 16)
        if state.screen == "systems" and index == state.sidebar_index:
            _text(surface, small, "FOCUS", 8, y + layout.sidebar_row_height - small.get_height() - 2,
                  side[2] - 16, _MINT) if layout.sidebar_row_height >= 30 else None
    _text(surface, body, "Titles", listing[0] + 4, listing[1] + 4, listing[2] - 8)
    _text(surface, small, f"{len(state.selected_games)} results", listing[0] + 4,
          listing[1] + 25, listing[2] - 8, _MUTED)
    rows = visible_window(len(state.selected_games), state.game_index, layout.list_rows)
    for index in rows:
        game = state.selected_games[index]
        y = listing[1] + 46 + (index - rows.start) * layout.list_row_height
        row = (listing[0] + 2, y, listing[2] - 4, layout.list_row_height - 2)
        if index == state.game_index:
            draw.rect(surface, _ACTIVE, row, border_radius=5)
            draw.rect(surface, _MINT, row, width=2, border_radius=5)
        marker = ">" if index == state.game_index else " "
        _text(surface, small, marker, row[0] + 4, y + 3, 10, _MINT)
        text_x = row[0] + 16
        focus_x = row[0] + row[2] - 46
        title_width = (focus_x - 4 - text_x if state.screen == "games" and index == state.game_index
                       else row[2] - 22)
        _text(surface, small, game.title, text_x, y + 2, title_width)
        profile = next(profile for profile in state.profiles if profile.identifier == game.system)
        if layout.list_row_height >= 40:
            _text(surface, small, profile.name, text_x, y + small.get_height() + 5,
                  row[2] - 22, _MUTED)
        if state.screen == "games" and index == state.game_index:
            _text(surface, small, "FOCUS", focus_x, y + 2, 42, _MINT)
    _text(surface, body, "Selected game", detail[0] + 8, detail[1] + 4, detail[2] - 16)
    draw.rect(surface, _CARD, cover, border_radius=6)
    draw.rect(surface, _EDGE, cover, width=1, border_radius=6)
    if thumbnail is None:
        _text(surface, small, "No cover available", cover[0] + 8,
              cover[1] + (cover[3] - small.get_height()) // 2, cover[2] - 16)
    else:
        tw, th = thumbnail.get_size()
        if tw <= 0 or th <= 0 or tw > layout.cover_target_size[0] or th > layout.cover_target_size[1]:
            raise ValueError("Thumbnail must fit cover_target_size without scaling")
        surface.blit(thumbnail, (cover[0] + (cover[2] - tw) // 2,
                                 cover[1] + (cover[3] - th) // 2))
    game = state.selected_game
    text_x, text_width = detail[0] + 8, detail[2] - 16
    _text(surface, body, game.title, text_x, cover[1] + cover[3] + 4, text_width)
    meta = f"{state.selected_profile.name} · {state.game_index + 1}/{len(state.selected_games)}"
    _text(surface, small, meta, text_x, cover[1] + cover[3] + 4 + body.get_height(),
          text_width - (65 if game.identifier in favorite_ids else 0), _MUTED)
    if game.identifier in favorite_ids:
        _text(surface, small, "Favorite", text_x + text_width - 60,
              cover[1] + cover[3] + 4 + body.get_height(), 60, _MINT)
    if state.screen == "preview":
        draw.rect(surface, _MINT, preview, width=2, border_radius=5)
        _text(surface, small, "FOCUS · Argv preview (read-only)", preview[0] + 8,
              preview[1] + 3, layout.preview_text_width, _MINT)
        if state.preview.startswith("Preview unavailable:"):
            _text(surface, small, state.preview, preview[0] + 8,
                  preview[1] + small.get_height() + 6, layout.preview_text_width)
        else:
            for i, line in enumerate(preview_lines[state.preview_offset:
                                                   state.preview_offset + layout.preview_rows]):
                if small.size(line)[0] > layout.preview_text_width:
                    raise ValueError("Wrap preview lines to preview_text_width before rendering")
                line_gap = 1 if compact else 2
                surface.blit(small.render(line, True, _INK),
                             (preview[0] + 8, preview[1] + small.get_height() + 6
                              + i * (small.get_height() + line_gap)))
    else:
        _text(surface, small, "X Details · preview only", preview[0], preview[1] + 2,
              preview[2], _MINT)
        if state.selected_profile.command is None:
            _text(surface, small, "No emulator command configured", preview[0],
                  preview[1] + small.get_height() + 5, preview[2], _MUTED)
    if filter_label:
        _text(surface, small, f"Filter: {filter_label}", listing[0] + 4,
              listing[1] + listing[3] - small.get_height() - 2, listing[2] - 8, _MUTED)
    if status:
        _text(surface, small, status, detail[0] + 8, detail[1] + detail[3] - small.get_height() - 2,
              detail[2] - 16, _MUTED)
    draw.rect(surface, _SIDE, footer)
    _text(surface, small, "D-pad Browse   Left/Right Panels   X Preview   O Back", 8,
          footer[1] + 3, footer[2] - 16)
    y = footer[1] + small.get_height() + 7
    draw.lines(surface, _MINT, True, ((9, y), (19, y), (19, y + 10), (9, y + 10)), 2)
    _text(surface, small, "Favorite", 25, y, 80)
    draw.lines(surface, _MINT, True, ((126, y + 10), (132, y), (138, y + 10)), 2)
    _text(surface, small, "Favorites view", 143, y, 110)
    _text(surface, small, "Options Search · Preview only", 266, y, footer[2] - 274)
    return layout
