"""Pure split-browser navigation over an already-filtered, nonempty catalog.

The caller owns filtering, favorites-view actions, preview-line wrapping and I/O.
Actions are up/down/left/right/select (Cross)/back (Circle); no global
controller mapping is changed here. A selected Favorites sidebar row is an
external action, not a system identifier or a change to the current view.
"""

from dataclasses import dataclass, replace
import json

from .catalog import Game
from .launch import preview_command
from .profiles import ConfigError, SystemProfile


_ACTIONS = frozenset(("up", "down", "left", "right", "select", "back"))


@dataclass(frozen=True)
class LibraryState:
    profiles: tuple[SystemProfile, ...]
    games: tuple[Game, ...]
    system_index: int = 0
    game_index: int = 0
    screen: str = "systems"
    preview: str = ""
    preview_offset: int = 0
    sidebar_index: int = 2
    all_games: bool = False

    @property
    def systems(self) -> tuple[SystemProfile, ...]:
        """Matching profiles in configured order (not catalog order)."""
        available = {game.system for game in self.games}
        return tuple(profile for profile in self.profiles if profile.identifier in available)

    @property
    def sidebar_rows(self) -> tuple[str, ...]:
        return ("All games", "Favorites", *(profile.name for profile in self.systems))

    @property
    def is_favorites_row(self) -> bool:
        """True only when Cross on the sidebar should invoke the caller's handler."""
        return self.screen == "systems" and self.sidebar_index == 1

    @property
    def selected_games(self) -> tuple[Game, ...]:
        if self.all_games:
            return self.games
        identifier = self.systems[self.system_index].identifier
        return tuple(game for game in self.games if game.system == identifier)

    @property
    def selected_game(self) -> Game:
        return self.selected_games[self.game_index]

    @property
    def selected_profile(self) -> SystemProfile:
        """Actual profile of the selected title, including in All games."""
        if not self.all_games:
            return self.systems[self.system_index]
        return next(profile for profile in self.profiles
                    if profile.identifier == self.selected_game.system)


def initial_library_state(profiles: tuple[SystemProfile, ...], games: tuple[Game, ...]) -> LibraryState:
    """Start at the first matching system/title after the caller applies filters."""
    if not games:
        raise ConfigError("Catalog requires at least one game")
    return LibraryState(profiles, games)


def advance_library(state: LibraryState, action: str, preview_lines: int = 0,
                    *, visible_rows: int = 4) -> LibraryState:
    """Advance one local input; preview_lines is the caller's wrapped line count."""
    if action not in _ACTIONS:
        raise ValueError(f"Unknown menu action: {action}")
    if state.screen == "systems":
        if action in ("up", "down"):
            step = -1 if action == "up" else 1
            row = (state.sidebar_index + step) % len(state.sidebar_rows)
            if row == 1:  # Moving focus over Favorites never changes the game context.
                return replace(state, sidebar_index=row)
            if row == 0:
                return replace(state, sidebar_index=row, all_games=True,
                               game_index=0 if not state.all_games else state.game_index)
            index = row - 2
            return replace(state, sidebar_index=row, all_games=False,
                           system_index=index, game_index=0 if state.all_games or
                           index != state.system_index else state.game_index)
        if action in ("right", "select") and not state.is_favorites_row:
            return replace(state, screen="games")
    elif state.screen == "games":
        if action in ("up", "down"):
            step = -1 if action == "up" else 1
            return replace(state, game_index=(state.game_index + step) % len(state.selected_games))
        if action in ("left", "back"):
            return replace(state, screen="systems")
        if action == "select":
            game = state.selected_game
            try:
                preview = json.dumps(preview_command(state.profiles, game.system, str(game.path)))
            except ConfigError as error:
                preview = f"Preview unavailable: {error}"
            return replace(state, screen="preview", preview=preview, preview_offset=0)
    elif state.screen == "preview":
        if action in ("left", "back"):
            return replace(state, screen="games")
        if action in ("up", "down"):
            step = -1 if action == "up" else 1
            limit = max(0, preview_lines - visible_rows)
            return replace(state, preview_offset=max(0, min(state.preview_offset + step, limit)))
    return state
