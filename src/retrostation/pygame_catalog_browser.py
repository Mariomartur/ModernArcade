"""Preview-only catalog browser with optional persistent favorites; never launches."""

import argparse
import os
from pathlib import Path

from .catalog import load_catalog
from .library_state import advance_library, initial_library_state
from .library_view import calculate_layout, render_library
from .covers import cover_path, cover_root
from .favorites import load_favorites, toggle_favorite
from .pygame_input import controller_action
from .profiles import ConfigError, load_systems
from .search import title_matches


KEYBOARD_ROWS = (tuple("ABCDEFGHIJ"), tuple("KLMNÑOPQRS"), tuple("TUVWXYZ012"),
                 tuple("3456789"), ("Space", "Erase", "Clear", "Apply", "Cancel"))


def wrap_text(text: str, font: object, width: int = 592) -> tuple[str, ...]:
    """Break even long unspaced JSON tokens without losing a character or argument."""
    lines = []
    line = ""
    for char in text:
        if line and font.size(line + char)[0] > width:
            lines.append(line)
            line = ""
        line += char
    lines.append(line)
    return tuple(lines)


def run_browser_window(config: Path, catalog: Path, pygame_module=None, controller_module=None,
                       *, search: str | None = None, system: str | None = None,
                       favorites: Path | None = None, covers: Path | None = None):
    """Validate metadata before pygame import; never open or check selected game files."""
    profiles = load_systems(config)
    all_games = load_catalog(catalog, profiles)
    if system is not None and system not in {profile.identifier for profile in profiles}:
        raise ConfigError(f"Unknown system: {system}")
    if not all_games:
        raise ConfigError("Catalog requires at least one game")
    cover_directory = cover_root(covers) if covers is not None else None

    favorite_ids = frozenset()
    favorites_only = False
    favorite_status = ""
    if favorites is not None:
        normalized = lambda path: os.path.normcase(os.path.abspath(path))
        if normalized(favorites) in {normalized(path) for path in
                                     (config, catalog, *(game.path for game in all_games))}:
            raise ConfigError("Favorites must use a separate file from profiles, catalog and games")
        favorite_ids = load_favorites(favorites, catalog)

    def matching_games(title, identifier):
        return tuple(game for game in all_games
                     if (identifier is None or game.system == identifier)
                     and title_matches(game.title, title)
                     and (not favorites_only or game.identifier in favorite_ids))

    games = matching_games(search, system)
    if not games:
        raise ConfigError("No games match the browser filters")
    state = initial_library_state(profiles, games)
    system_ids = (None, *(profile.identifier for profile in profiles))
    draft = None
    keyboard_mode = False
    keyboard_row = keyboard_column = 0
    filter_error = ""
    if pygame_module is None:
        import pygame as pygame_module
    if controller_module is None:
        from pygame._sdl2 import controller as controller_module

    pygame_module.init()
    opened = []
    try:
        controller_module.init()
        try:
            for index in range(controller_module.get_count()):
                if controller_module.is_controller(index):
                    opened.append(controller_module.Controller(index))
            screen = pygame_module.display.set_mode((1280, 720))
            def update_caption():
                title = (search or "All titles")[:40]
                pygame_module.display.set_caption(
                    f"RetroStation - preview only | Start/F2: filters | {len(games)} games | "
                    f"Title: {title} | System: {system or 'All systems'}"
                    + (f" | Square/F: mark | Triangle/F3: {'Favorites only' if favorites_only else 'All games'}"
                       if favorites is not None else ""))

            update_caption()
            font = pygame_module.font.Font(None, 36)
            keyboard_font = pygame_module.font.Font(None, 24)
            library_fonts = {role: pygame_module.font.Font(None, size) for role, size in
                             (("title", 32), ("body", 19), ("small", 15))}
            layout = calculate_layout(screen.get_size())
            clock = pygame_module.time.Clock()
            cover_id = None
            thumbnail = None

            def preview_lines():
                return wrap_text(state.preview, library_fonts["small"], layout.preview_text_width)

            def selected_thumbnail():
                nonlocal cover_id, thumbnail
                if cover_directory is None:
                    return None
                identifier = state.selected_game.identifier
                if identifier != cover_id:
                    cover_id = identifier
                    thumbnail = None
                    path = cover_path(cover_directory, identifier)
                    if path is not None:
                        try:
                            image = pygame_module.image.load(str(path)).convert_alpha()
                            width, height = image.get_size()
                            if width > 0 and height > 0:
                                target_width, target_height = layout.cover_target_size
                                ratio = min(target_width / width, target_height / height)
                                size = (max(1, int(width * ratio)), max(1, int(height * ratio)))
                                thumbnail = pygame_module.transform.smoothscale(image, size)
                        except (OSError, pygame_module.error, ValueError):
                            pass
                return thumbnail

            def field_line(label, value, face=font):
                prefix = f"{label}: "
                if face.size(prefix + value)[0] <= 592:
                    return prefix + value
                while value and face.size(prefix + "..." + value)[0] > 592:
                    value = value[1:]
                return prefix + "..." + value

            def draw_keyboard_hint():
                color = (240, 240, 240)
                x, y = 24, 100

                def text_run(label):
                    nonlocal x
                    screen.blit(keyboard_font.render(label, True, color), (x, y))
                    x += keyboard_font.size(label)[0]

                text_run("D-pad: move; X: key; O: cancel; ")
                pygame_module.draw.lines(screen, color, True,
                                         ((x + 2, y + 3), (x + 14, y + 3),
                                          (x + 14, y + 15), (x + 2, y + 15)), 2)
                x += 18
                text_run(": erase; ")
                pygame_module.draw.lines(screen, color, True,
                                         ((x + 2, y + 15), (x + 8, y + 3), (x + 14, y + 15)), 2)
                x += 18
                text_run(": system")

            def draw():
                screen.fill((20, 24, 32))
                if draft is not None:
                    name = next((profile.name for profile in profiles
                                 if profile.identifier == draft["system"]), "All systems")
                    if keyboard_mode:
                        lines = ("FILTERS - PREVIEW ONLY",
                                 field_line("Title", draft["search"], keyboard_font),
                                 field_line("System", name, keyboard_font))
                        for index, line in enumerate(lines):
                            screen.blit(keyboard_font.render(line, True, (240, 240, 240)),
                                        (24, 16 + 28 * index))
                        draw_keyboard_hint()
                        for row, keys in enumerate(KEYBOARD_ROWS):
                            spacing = 114 if row == len(KEYBOARD_ROWS) - 1 else 56
                            for column, label in enumerate(keys):
                                focused = (row, column) == (keyboard_row, keyboard_column)
                                label = f"[{label}]" if focused else label
                                screen.blit(keyboard_font.render(label, True, (240, 240, 240)),
                                            (24 + spacing * column, 140 + 32 * row))
                        if filter_error:
                            screen.blit(keyboard_font.render(filter_error, True, (255, 210, 110)),
                                        (24, 312))
                        pygame_module.display.flip()
                        return
                    lines = ("FILTERS - PREVIEW ONLY",
                             field_line("Title", draft["search"]), field_line("System", name),
                             "Type title; Backspace erases",
                             "Left/Right: system; Delete: reset",
                             "Enter/Cross (X): apply; Esc/Circle (O): cancel")
                    if filter_error:
                        lines += (filter_error,)
                else:
                    render_library(screen, state, pygame_module, fonts=library_fonts,
                                   thumbnail=selected_thumbnail(),
                                   preview_lines=preview_lines() if state.screen == "preview" else (),
                                   favorite_ids=favorite_ids, favorites_view=favorites_only,
                                   filter_label=f"{search or 'All titles'} · {system or 'All systems'}",
                                   status=favorite_status)
                    pygame_module.display.flip()
                    return
                for index, line in enumerate(lines):
                    screen.blit(font.render(line, True, (240, 240, 240)), (24, 32 + 48 * index))
                pygame_module.display.flip()

            running = True
            while running:
                for event in pygame_module.event.get():
                    if event.type == pygame_module.QUIT:
                        running = False
                        break
                    button = event.button if event.type == pygame_module.CONTROLLERBUTTONDOWN else None
                    start = button == pygame_module.CONTROLLER_BUTTON_START
                    if start or (draft is None and event.type == pygame_module.KEYDOWN
                                 and event.key == pygame_module.K_F2):
                        if draft is None:
                            draft = {"search": "", "system": system}
                            filter_error = ""
                            pygame_module.key.start_text_input()
                        keyboard_mode = start
                        keyboard_row = keyboard_column = 0
                        continue
                    action = controller_action(event, pygame_module)
                    if draft is not None:
                        pressed = event.key if event.type == pygame_module.KEYDOWN else None
                        if keyboard_mode and button is not None:
                            direction = {
                                pygame_module.CONTROLLER_BUTTON_DPAD_UP: (-1, 0),
                                pygame_module.CONTROLLER_BUTTON_DPAD_DOWN: (1, 0),
                                pygame_module.CONTROLLER_BUTTON_DPAD_LEFT: (0, -1),
                                pygame_module.CONTROLLER_BUTTON_DPAD_RIGHT: (0, 1),
                            }.get(button)
                            if direction is not None:
                                vertical, horizontal = direction
                                keyboard_row = (keyboard_row + vertical) % len(KEYBOARD_ROWS)
                                keys = KEYBOARD_ROWS[keyboard_row]
                                keyboard_column = (min(keyboard_column, len(keys) - 1) + horizontal) % len(keys)
                                continue
                            if button == pygame_module.CONTROLLER_BUTTON_X:
                                pressed = pygame_module.K_BACKSPACE
                            elif button == pygame_module.CONTROLLER_BUTTON_Y:
                                index = (system_ids.index(draft["system"]) + 1) % len(system_ids)
                                draft["system"] = system_ids[index]
                                filter_error = ""
                                continue
                            elif action == "select":
                                label = KEYBOARD_ROWS[keyboard_row][keyboard_column]
                                if label in ("Apply", "Cancel"):
                                    action = "select" if label == "Apply" else "back"
                                elif label in ("Erase", "Clear"):
                                    pressed = (pygame_module.K_BACKSPACE if label == "Erase"
                                               else pygame_module.K_DELETE)
                                    action = None
                                else:
                                    draft["search"] += " " if label == "Space" else label
                                    filter_error = ""
                                    continue
                        if event.type == pygame_module.TEXTINPUT:
                            draft["search"] += event.text
                            filter_error = ""
                        elif pressed == pygame_module.K_BACKSPACE:
                            draft["search"] = draft["search"][:-1]
                            filter_error = ""
                        elif pressed == pygame_module.K_DELETE:
                            draft = {"search": "", "system": None}
                            filter_error = ""
                        elif pressed in (pygame_module.K_LEFT, pygame_module.K_RIGHT):
                            step = -1 if pressed == pygame_module.K_LEFT else 1
                            index = (system_ids.index(draft["system"]) + step) % len(system_ids)
                            draft["system"] = system_ids[index]
                            filter_error = ""
                        elif pressed == pygame_module.K_ESCAPE or action == "back":
                            draft = None
                            pygame_module.key.stop_text_input()
                        elif pressed == pygame_module.K_RETURN or action == "select":
                            matches = matching_games(draft["search"], draft["system"])
                            if not matches:
                                filter_error = ("No matches. Edit or Clear to reset." if keyboard_mode
                                                else "No matches. Edit or Delete to clear.")
                            else:
                                search, system = draft["search"], draft["system"]
                                games = matches
                                state = initial_library_state(profiles, games)
                                draft = None
                                pygame_module.key.stop_text_input()
                                update_caption()
                        continue
                    pressed = event.key if event.type == pygame_module.KEYDOWN else None
                    button = event.button if event.type == pygame_module.CONTROLLERBUTTONDOWN else None
                    mark = pressed == pygame_module.K_f or button == pygame_module.CONTROLLER_BUTTON_X
                    view = pressed == pygame_module.K_F3 or button == pygame_module.CONTROLLER_BUTTON_Y
                    view = view or (action == "select" and state.is_favorites_row)
                    if mark or view:
                        favorite_status = ""
                        if favorites is None:
                            favorite_status = "Favorites disabled; use --favorites FILE."
                        elif view:
                            favorites_only = not favorites_only
                            matches = matching_games(search, system)
                            if not matches:
                                favorites_only = False
                                favorite_status = "No favorites match. View unchanged."
                            else:
                                games = matches
                                state = initial_library_state(profiles, games)
                            update_caption()
                        elif state.screen in ("games", "preview"):
                            game = state.selected_games[state.game_index]
                            try:
                                saved = toggle_favorite(favorites, catalog, game.identifier)
                            except ConfigError:
                                favorite_status = "Cannot save favorites; previous state kept."
                            else:
                                favorite_ids = saved
                                if favorites_only:
                                    matches = matching_games(search, system)
                                    if not matches:
                                        favorites_only = False
                                        favorite_status = "No favorites match. Showing all matches."
                                        matches = matching_games(search, system)
                                    games = matches
                                    state = initial_library_state(profiles, games)
                                update_caption()
                        continue
                    if button == pygame_module.CONTROLLER_BUTTON_DPAD_LEFT:
                        action = "left"
                    elif button == pygame_module.CONTROLLER_BUTTON_DPAD_RIGHT:
                        action = "right"
                    elif pressed == pygame_module.K_LEFT:
                        action = "left"
                    elif pressed == pygame_module.K_RIGHT:
                        action = "right"
                    if action is not None:
                        favorite_status = ""
                        count = len(preview_lines()) if state.screen == "preview" else 0
                        state = advance_library(state, action, count, visible_rows=layout.preview_rows)
                if not running:
                    break
                draw()
                clock.tick(30)
            return state
        finally:
            if draft is not None:
                pygame_module.key.stop_text_input()
            for device in opened:
                device.quit()
            controller_module.quit()
    finally:
        pygame_module.quit()


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Browse a game catalog and preview JSON argv; optional favorites write preferences only, no launches",
        epilog="Use --window --config PROFILES --catalog CATALOG exactly once each. "
               "Optional --search TEXT and --system ID occur at most once each and combine with AND. "
               "Search is a literal case- and accent-insensitive title substring (including N/Ñ); system IDs match exactly. "
               "An empty result is refused before opening a window. "
               "F2 edits filters: each new editor starts with an empty title; the applied system stays selected. "
               "Type a title, Left/Right changes system, Backspace erases, "
               "Delete clears both filters, Enter/Cross (X) applies, Esc/Circle (O) cancels. "
               "Start opens the controller keyboard (A-Z, Ñ, 0-9, Space): D-pad moves, "
               "Cross (X) chooses a key, Square erases, Triangle cycles systems, Circle (O) cancels. "
               "Its last row has Erase, Clear, Apply and Cancel. "
               "Physical typing also edits this same draft; Start switches an F2 draft to the keyboard without clearing it. "
               "Applying returns to the first matching system; no matches keeps the editor open. "
               "The fixed 1280x720 library split shows sidebar, titles and selected game together. "
               "D-pad Up/Down wraps sidebar or titles; Left/Right switches panels. "
               "Cross (X) on a system opens titles, on a title opens read-only four-line JSON argv preview; "
               "Circle (O) returns to the same selection; preview Up/Down scrolls wrapped lines. "
               "All games spans filtered systems; Cross on the Favorites sidebar row toggles favorites view. "
               "Optional --favorites FILE enables persistent per-catalog preferences: "
               "Square/F marks a game, Triangle/F3 toggles the favorites view (AND with title/system). "
               "Without it no preferences are read or written. Optional --covers DIR reads only local "
               "<game-id>.png, then .jpg, then .jpeg for the selected game in all panels; "
               "missing or invalid images show No cover. Games need not exist; no launches.",
    )
    parser.add_argument("--window", action="count", default=0, help="Open the preview-only controller window")
    parser.add_argument("--config", type=Path, action="append", help="UTF-8 TOML system profiles")
    parser.add_argument("--catalog", type=Path, action="append", help="UTF-8 TOML game catalog")
    parser.add_argument("--search", action="append", help="Filter titles by literal substring (ignores case and accents)")
    parser.add_argument("--system", action="append", help="Filter by exact configured system ID")
    parser.add_argument("--favorites", type=Path, action="append",
                        help="Separate private JSON preferences file for this catalog (at most once)")
    parser.add_argument("--covers", type=Path, action="append",
                        help="Existing directory of local cover images; read-only, at most once")
    args = parser.parse_args()
    for field in ("search", "system", "favorites", "covers"):
        if getattr(args, field) is not None and len(getattr(args, field)) != 1:
            parser.error("--" + field + " must be provided at most once")
    if args.window != 1 or args.config is None or len(args.config) != 1 or args.catalog is None or len(args.catalog) != 1:
        parser.error("--window, --config and --catalog must be provided exactly once")
    try:
        run_browser_window(args.config[0], args.catalog[0],
                           search=args.search[0] if args.search is not None else None,
                           system=args.system[0] if args.system is not None else None,
                           favorites=args.favorites[0] if args.favorites is not None else None,
                           covers=args.covers[0] if args.covers is not None else None)
    except ConfigError as error:
        parser.error(str(error))
    except ModuleNotFoundError as error:
        if error.name != "pygame" and not error.name.startswith("pygame."):
            raise
        parser.error("pygame-ce is required for --window; use the authorized isolated environment")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
