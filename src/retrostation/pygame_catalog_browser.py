"""Independent read-only pygame controller catalog browser (never launches processes)."""

import argparse
from pathlib import Path

from .catalog import load_catalog
from .catalog_browser import advance_browser, initial_state, list_lines
from .pygame_input import controller_action
from .profiles import ConfigError, load_systems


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
                       *, search: str | None = None, system: str | None = None):
    """Validate metadata before pygame import; never open or check selected game files."""
    profiles = load_systems(config)
    all_games = load_catalog(catalog, profiles)
    if system is not None and system not in {profile.identifier for profile in profiles}:
        raise ConfigError(f"Unknown system: {system}")
    if not all_games:
        raise ConfigError("Catalog requires at least one game")

    def matching_games(title, identifier):
        return tuple(game for game in all_games
                     if (identifier is None or game.system == identifier)
                     and (title is None or title.casefold() in game.title.casefold()))

    games = matching_games(search, system)
    if not games:
        raise ConfigError("No games match the browser filters")
    state = initial_state(profiles, games)
    system_ids = (None, *(profile.identifier for profile in profiles))
    draft = None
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
            screen = pygame_module.display.set_mode((640, 360))
            def update_caption():
                title = (search or "All titles")[:40]
                pygame_module.display.set_caption(
                    f"RetroStation - preview only | F2: filters | {len(games)} games | "
                    f"Title: {title} | System: {system or 'All systems'}")

            update_caption()
            font = pygame_module.font.Font(None, 36)
            clock = pygame_module.time.Clock()

            def preview_lines():
                return wrap_text(state.preview, font)

            def field_line(label, value):
                prefix = f"{label}: "
                if font.size(prefix + value)[0] <= 592:
                    return prefix + value
                while value and font.size(prefix + "..." + value)[0] > 592:
                    value = value[1:]
                return prefix + "..." + value

            def draw():
                screen.fill((20, 24, 32))
                if draft is not None:
                    name = next((profile.name for profile in profiles
                                 if profile.identifier == draft["system"]), "All systems")
                    lines = ("FILTERS - PREVIEW ONLY",
                             field_line("Title", draft["search"]), field_line("System", name),
                             "Type title; Backspace erases",
                             "Left/Right: system; Delete: reset",
                             "Enter/A: apply; Esc/B: cancel")
                    if filter_error:
                        lines += (filter_error,)
                elif state.screen == "preview":
                    game = state.selected_games[state.game_index]
                    system = state.systems[state.system_index]
                    lines = ("PREVIEW ONLY - NO LAUNCH", f"{game.title} ({system.name})",
                             *preview_lines()[state.preview_offset:state.preview_offset + 4])
                else:
                    lines = list_lines(state)
                for index, line in enumerate(lines):
                    screen.blit(font.render(line, True, (240, 240, 240)), (24, 32 + 48 * index))
                pygame_module.display.flip()

            running = True
            while running:
                for event in pygame_module.event.get():
                    if event.type == pygame_module.QUIT:
                        running = False
                        break
                    if (draft is None and event.type == pygame_module.KEYDOWN
                            and event.key == pygame_module.K_F2):
                        draft = {"search": search or "", "system": system}
                        filter_error = ""
                        pygame_module.key.start_text_input()
                        continue
                    action = controller_action(event, pygame_module)
                    if draft is not None:
                        pressed = event.key if event.type == pygame_module.KEYDOWN else None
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
                                filter_error = "No matches. Edit or Delete to clear."
                            else:
                                search, system = draft["search"], draft["system"]
                                games = matches
                                state = initial_state(profiles, games)
                                draft = None
                                pygame_module.key.stop_text_input()
                                update_caption()
                        continue
                    if action is not None:
                        count = len(preview_lines()) if state.screen == "preview" else 0
                        state = advance_browser(state, action, count)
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
        description="Browse a read-only game catalog and preview JSON argv with a controller; no launches",
        epilog="Use --window --config PROFILES --catalog CATALOG exactly once each. "
               "Optional --search TEXT and --system ID occur at most once each and combine with AND. "
               "Search is a literal Unicode casefolded title substring; system IDs match exactly. "
               "An empty result is refused before opening a window. "
               "F2 edits filters: type a title, Left/Right changes system, Backspace erases, "
               "Delete clears both filters, Enter/A applies, Esc/B cancels. "
               "Applying returns to the first system; no matches keeps the editor open. "
               "D-pad navigates (including wrapped preview lines); A selects/previews; B returns. "
               "Games need not exist; this command cannot start an emulator.",
    )
    parser.add_argument("--window", action="count", default=0, help="Open the preview-only controller window")
    parser.add_argument("--config", type=Path, action="append", help="UTF-8 TOML system profiles")
    parser.add_argument("--catalog", type=Path, action="append", help="UTF-8 TOML game catalog")
    parser.add_argument("--search", action="append", help="Filter titles by literal substring (Unicode casefold)")
    parser.add_argument("--system", action="append", help="Filter by exact configured system ID")
    args = parser.parse_args()
    for field in ("search", "system"):
        if getattr(args, field) is not None and len(getattr(args, field)) != 1:
            parser.error("--" + field + " must be provided at most once")
    if args.window != 1 or args.config is None or len(args.config) != 1 or args.catalog is None or len(args.catalog) != 1:
        parser.error("--window, --config and --catalog must be provided exactly once")
    try:
        run_browser_window(args.config[0], args.catalog[0],
                           search=args.search[0] if args.search is not None else None,
                           system=args.system[0] if args.system is not None else None)
    except ConfigError as error:
        parser.error(str(error))
    except ModuleNotFoundError as error:
        if error.name != "pygame" and not error.name.startswith("pygame."):
            raise
        parser.error("pygame-ce is required for --window; use the authorized isolated environment")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
