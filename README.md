# ModernArcade — RetroStation

RetroStation is an **application we build** to organize and launch existing console emulators from one place. The ASUS laptop is its first controller-driven, offline-capable target, not the whole product. Begin the safe Python core in parallel with [Sprint 0](docs/sprint-0.md); verify the machine and protect existing data before further installations or changing an operating system.

## Quick path

1. Read the [master plan](docs/RetroStation_Master_Plan.md), especially sections 8–11. Its earlier hardware readings are from October 17, 2026, not a fresh diagnosis.
2. Work through the [Sprint 0 checklist](docs/sprint-0.md). Summarize only safe, non-sensitive findings. This does not block read-only app development.
3. Use [ADR-001](docs/decisions/ADR-001-platform-and-frontend.md) for the Windows 11 first-prototype choice; the UI toolkit and final OS remain undecided. Sprint 0 safety checks must be completed before treating the hardware milestone as finished or making system changes.
4. Track the DS trials in the [test matrix](docs/test-matrix.md); the owner observed a game launched from the controller menu and returned to the menu using the controller. The owner has since reported that the requested validation was performed and the session was stable; see the attributed update in the test matrix for scope and missing measurements.

## Development environment

Use the ignored repository-local `.venv` with Python 3.14.5. See [the development quick path](docs/development.md) for PowerShell and Git Bash commands; no global installation or PATH change is needed.

## Run the app core

The Python 3.11+ core lists configured consoles and previews argument vectors for a selected system/game. `systems` and `preview` never start an emulator. The separate `launch` command **does** run the executable named by a trusted local profile after explicit confirmation; the controller-first menu below is an optional prototype. Neither installs emulators. `config/examples/profiles.toml` is synthetic, not a claim that its emulators or core are installed.

```sh
PYTHONPATH=src python3 -B -m retrostation --config config/examples/profiles.toml systems
PYTHONPATH=src python3 -B -m retrostation --config config/examples/profiles.toml preview --system nes --game example.rom
python3 -B -m unittest discover -s tests -v
```

## Game catalog

The independent catalog CLI lists titles, previews arguments by game ID, and adds validated titles to an existing catalog. `list` and `preview` are **read-only and game-free**. `add` changes only the catalog file: none of these commands scan folders, open games, check game existence, or start emulators. The synthetic `example-nes` entry does not point to an installed game.

```sh
PYTHONPATH=src python3 -B -m retrostation.catalog --config config/examples/profiles.toml --catalog config/examples/catalog.toml list
PYTHONPATH=src python3 -B -m retrostation.catalog --config config/examples/profiles.toml --catalog config/examples/catalog.toml list --search example --system nes
PYTHONPATH=src python3 -B -m retrostation.catalog --config config/examples/profiles.toml --catalog config/examples/catalog.toml preview --game-id example-nes
```

To add a title without editing TOML, use your existing catalog and a configured system:

```sh
PYTHONPATH=src python3 -B -m retrostation.catalog --config config/examples/profiles.toml --catalog /path/to/your/catalog.toml add --id example-new --title "New title" --system nes --path missing/game.bin
```

Supply `--config` and `--catalog` **exactly once each**, before `list`, `preview`, or `add`. Supply all four `add` fields (`--id`, `--title`, `--system`, `--path`) exactly once. `add` trims fields, rejects duplicate IDs and invalid data without changing the catalog, and prints `Added game: <id>` on success. It appends a `[[games]]` row while retaining original comments and relative paths; the catalog must already exist. `list [--search TEXT] [--system ID]` prints TSV columns `id`, `title`, `system`, resolved `path` in catalog order. Each optional flag is accepted at most once, only on `list`. Search matches a literal substring of the title, ignoring Unicode case and diacritics (including Ñ/N); it does not search IDs or paths and is not regex or fuzzy matching; an empty search matches all titles. System IDs match configured profiles exactly, including case; unknown systems exit with code 2. Together the filters use AND, with no matches producing empty output and exit code 0. All profile and catalog metadata is validated before filtering. `preview` prints the same JSON argument array as the existing preview, without execution. Catalogs are UTF-8 TOML with `[[games]]` rows, each requiring nonempty string fields `id`, `title`, `system`, and `path` (no tabs or newlines). IDs must be unique, systems must exist in the supplied profile file, and unknown fields or invalid rows are rejected with exit code 2. Relative game paths are resolved against the **catalog file directory**, not the current working directory; absolute paths are kept. The catalog CLI never launches a process; the separate opt-in controller launcher below can select catalog games. There is no SQLite catalog.

The separate **preview-only catalog browser** opens a controller window without launching processes. With pygame-ce available, run:

```sh
PYTHONPATH=src python3 -B -m retrostation.pygame_catalog_browser --window --config config/examples/profiles.toml --catalog config/examples/catalog.toml
```

To open a filtered browser, append `--search "example" --system nes` to the browser command. Both filters are optional and accepted at most once each. They combine with AND: search matches a literal case- and accent-insensitive title substring (including Ñ/N; an empty string matches all titles), and system IDs match configured profiles exactly, including case. Filters retain profile/catalog order. The default fixed 1280×720 **Library split** presents All games, Favorites and platforms in a sidebar beside a title list and persistent selected-game details, even with sidebar focus. The compact cover frame is about 80% of the earlier detail width; below the details heading, the upper cover and lower existing-information areas share the height 50/50. The lower area shows the current title, system, status and argv preview, not new descriptions. The renderer has component checks at 640×360; the application window is fixed at 1280×720, with no resize/fullscreen feature. The whole catalog is validated before filtering; an unknown system or no matching games exits with code 2 before pygame starts. During the window session, press **F2** to edit these filters using a physical keyboard: every new editor session starts with an empty title draft while keeping the applied system selected. Type a title, use Backspace to erase the last character, and Left/Right to cycle configured systems (including All systems). Delete resets both draft filters; Enter or controller Cross (X, SDL A) applies them and returns to the first matching system. Esc or controller Circle (O, SDL B) cancels and restores the previous screen, selection and filters. A no-match result keeps the editor open with the draft intact so you can edit, reset or cancel; the startup CLI still refuses no matches before opening pygame. The window title shows the applied filters, matching-game count and F2 shortcut. Filter changes stay in memory and never rewrite the catalog or start a process. Controller text entry uses the same draft through the on-screen keyboard described below; physical typing remains available.

Supply `--window`, `--config` and `--catalog` exactly once each; this command has no `--game` or `--confirm` option. The sidebar contains **All games**, **Favorites** (a view toggle), then systems with games in profile order; titles stay in catalog order. All games spans the filtered catalog. D-pad Up/Down wraps within the focused sidebar or title list, and Left/Right moves between panels. Cross (X, SDL A) from a system opens titles, from a title opens a **read-only JSON argv preview** (four visible wrapped lines), and from the Favorites sidebar row toggles favorites-only just like Triangle/F3. Preview Up/Down scrolls wrapped lines. Circle (O, SDL B) or Left returns from preview to the same title, or from titles to the sidebar without losing title selection. Cross in preview never confirms or launches. Missing profile commands show a preview-unavailable message. An empty catalog is refused before the window opens. Selected game paths are not checked or read. This is distinct from the game-free synthetic menu and the opt-in process launcher below.

### Search with a controller

Press **Start** (Options on a mapped DualShock 4) to open the on-screen filter keyboard with a blank title draft and the current applied system. Pressing Start while an F2 editor is already open switches to the on-screen keyboard **without clearing the in-progress draft**. Nothing is applied until you choose Apply or press physical Enter; Cancel leaves active filters, results and selection unchanged.

| Control | Action inside the on-screen editor |
|---|---|
| D-pad | Move the bracketed focus; edges wrap, shorter rows clamp the column |
| Cross (X; SDL A) | Choose a letter, Ñ, digit or last-row action |
| □ Square (SDL X) | Erase the last character |
| △ Triangle (SDL Y) | Cycle configured systems, including All systems |
| Circle (O; SDL B) | Cancel, restoring the previous view and selection |
| Last row | Space, Erase, Clear (title and system), Apply, Cancel |

You can mix controller entry with physical typing, Backspace, Delete and Left/Right for systems. The F2-only editor keeps its existing Enter/Cross apply behavior; in the on-screen keyboard Cross chooses the focused key instead. No matches retains the draft and offers Clear or Cancel. Favorites shortcuts are inactive in either editor. Search ignores case and diacritics in the CLI and browser: `pokemon` matches `Pokémon`, and N matches Ñ; titles and files are never rewritten. Literal punctuation, catalog order and exact system IDs are unchanged.

The owner observed opening the keyboard, typing, applying search and cancelling on a DualShock 4; in later window trials, the owner confirmed the title was blank on reopening and the controls were legible. The owner has now confirmed the drawn □/△ erase/system outlines look good and all controls work in the actual window. Apply still returns to the first matching system in the library split; Cross moves focus to its titles, which can open a JSON argv preview only. The browser never launches a game.

### Local covers (optional)

Add `--covers /path/to/covers` to the preview-only catalog browser command to show the selected game's local cover in the details panel **even while the sidebar has focus**, as well as in titles and preview. The folder must already exist (relative paths use the current working directory); an invalid folder exits with code 2 before pygame starts. This option is accepted at most once. Leave it out to avoid all cover lookup/image API reads; the new split layout still shows a No cover available placeholder. The filter editor keeps its existing separate layout and controls.

Name files `<game-id>.png`, `<game-id>.jpg`, or `<game-id>.jpeg` using lowercase extensions. The first existing candidate in that order is used; if it is corrupt, later extensions are not tried. Only IDs matching ASCII letters/digits followed by ASCII letters/digits, `_` or `-` can have a cover; other valid catalog IDs simply show **No cover**. Lookup resolves paths under the chosen directory and rejects links escaping it. Missing, unreadable, corrupt or unsupported images also show **No cover** without interrupting navigation. Images fit inside the split detail panel without distortion at the renderer's cover target size. Long titles show their beginning with a clipping indicator where space permits, leaving stored titles unchanged; JSON arguments wrap without truncation to the small-font preview width and scroll four visible lines at a time. Cover selection caches just the current thumbnail (including a failed load), not the collection.

Covers are local, read-only and optional: there are no downloads, catalog edits, game-directory scans, game reads or launches. The selected folder is trusted local single-user input, not an OS sandbox or a defense against concurrently replaced links. Use artwork you are entitled to use and keep private artwork outside Git. Downloadable artwork, metadata and the complete frontend remain future work.

Historical local-cover evidence (before Library split): targeted verification passed 32 browser checks and the containment guard; the full suite ran 100 tests (99 passed, one skipped because Windows denied creation of a real symlink). A pygame-ce 2.5.8 headless probe exercised normal PNG/JPEG, indexed 8-bit PNG and transparent PNG (alpha 77 preserved in that probe), scaling, cache, read-only fallback and navigation. In a separate synthetic, game-free cover window, the owner said «La verdad que se ve genial, me encanta cómo está hecho el display de las portadas». That was general visual approval, not manual confirmation of every format or missing/corrupt state. The owner later confirmed their own two local covers displayed correctly; private preview files and artwork stay outside Git. For the current downscaled thumbnail, a later probe measured alpha 75 from source alpha 77, matching the direct SDL transform; do not infer identical alpha values after scaling. Window exit code alone is not visual proof.

**Library split closeout (recorded December 31, 2026; trial date not supplied):** the owner rated navigation comfort «de comodidad es un 10/10 y va genial», asked first for smaller covers and then for a taller 50/50 layout using the existing information, and accepted the final distribution: «Me gusta mucho esta distribución, podemos cerrar estas tareas, está genial». This is approval of the overall presentation, not separate manual confirmation of every format, error, favorite or preview case. The final full suite ran 118 tests (117 passed, one Windows real-symlink privilege skip); focused model/renderer/browser checks passed 50. An independently frozen integration candidate passed 48 focused checks before the later isolated geometry changes. Parent-run pygame-ce 2.5.8 integration observed 26 frames, and real-font geometry checks at 1280×720 and 640×360 confirmed equal 268/268 and 111/111 cover/information heights, portrait/landscape fit, four complete argv rows separated from status, contained text, no image I/O without `--covers` and unchanged synthetic fixture bytes. These technical checks do not substitute for unreported individual manual cases. The preview browser never launches an emulator; the full app milestone, downloadable artwork/descriptions/metadata and final toolkit decision remain open. See the [attributed trial record](docs/test-matrix.md).

### Persistent favorites (optional)

Add `--favorites /path/to/private/favorites.json` to the preview browser command to enable preferences for that catalog. Use an existing private directory outside Git; the file may initially be absent. Without this option, the browser reads and writes no preferences; the new split layout remains the default.

- In a title list or preview, **Square** (SDL X) or keyboard **F** marks/unmarks the selected game. The detail panel's **Favorite** label identifies marked titles; a successful toggle is saved before the display changes and restored when reopening with the same catalog/file.
- **Triangle** (SDL Y) or **F3** toggles favorites-only, combined with the applied title/system filters using AND. Entering or leaving this view starts at the first matching system. If none match, the current view remains and shows a message; removing its last matching favorite returns to regular title/system results automatically.
- F2 editing still works; Delete clears its title/system draft, not the separate favorites-only mode. Favorite shortcuts are inactive while editing, so typing `f` cannot change a preference.
- Invalid or mismatched preferences are refused before pygame starts. Failed saves show a message and retain the prior visible/stored state. The browser refuses known profile/catalog/game paths as preference destinations. `--favorites` is accepted at most once.

Only the separate preferences file is written; profiles, catalog and games are untouched and no emulator is launched. The file is bound to the canonical catalog location, with orphan IDs preserved. Do not share one file between catalogs or concurrent writers. See the [storage and recovery contract](docs/favorites.md). These controls have synthetic tests; this is not evidence of an interactive hardware trial.

The synthetic menu still runs independently of pygame-ce and does not open a window or game:

```sh
PYTHONPATH=src python3 -B -m retrostation.menu --simulate down select back
```

Provide `--simulate` once with the actions in order. It shows a sample two-system menu, a mock preview and a return to the menu. The optional **game-free** window uses the same state and pygame-ce's mapped controller button events. An isolated Windows Python 3.14 environment under the owner's Desktop test sandbox contains the pinned optional dependency in `requirements-ui.txt`; global Python and games are untouched. From PowerShell at the repository root, after connecting the controller:

```powershell
$env:PYTHONPATH = (Resolve-Path src).Path
$uiPython = Join-Path ([Environment]::GetFolderPath("Desktop")) 'prueba_emu_nds_1\ui-venv\Scripts\python.exe'
& $uiPython -B -m retrostation.pygame_menu --window
```

D-pad moves, A selects the mock preview, B returns, and the window's close button exits. Without launch options, **no emulator is launched**. The owner reported that D-pad/A/B worked in this game-free Windows menu on 2026-11-05; process completion alone did not prove it.

The separate opt-in `retrostation.pygame_launch_menu --window --config <private-profile> --game <copied-game> --confirm` command lists configured systems and reuses `launch_game` after selecting a system with A **and** confirming on screen with A again; B cancels. Alternatively, `retrostation.pygame_launch_menu --window --config <private-profile> --catalog <catalog.toml> --confirm` lists only systems with catalog games (profile order); A opens their games (catalog order), A on a game opens a save-warning confirmation, and A again starts the selected game. D-pad wraps and scrolls lists longer than six rows, keeping the selection visible; B cancels confirmation or returns to games/systems. Returning to systems keeps its selected row, while reopening a system starts at its first game. An empty catalog is refused before opening pygame. The catalog may be inside Git, but the private profile, selected game and executable must pass the existing outside-Git launch checks. Each option must occur exactly once; `--game` and `--catalog` are mutually exclusive. The original game-free `retrostation.pygame_menu --window` command still rejects launch options. The launcher displays the external process status after the emulator closes, then B returns to the menu. Each window session permits **at most one** confirmed launch attempt (including a refused attempt); close the window after returning. Both config and game must be outside Git; a real emulator may write saves. The owner observed a real game open from this menu and return to the controllable menu on 2026-11-17 using isolated copies; that historical run alone did not establish offline use or stability. The owner later confirmed the requested validation and a stable session; see the test matrix. **Do not launch the owner's game again without separate authorization and a protected save backup.**

In Windows PowerShell, set `$env:PYTHONPATH = "src"` and replace `python3` with `python` in these commands. `systems` prints tab-separated `id`, `name`, and `emulator` per configured system in file order. `preview` prints a JSON argument array; it never executes it, checks whether the named emulator is installed, or requires the game path to exist. Provide `--config` **exactly once**. Profile files must use UTF-8 encoding; invalid encoding produces a `Cannot read profiles:` error with exit code 2, without launching a process or changing the file. Each `[[systems]]` entry requires `id`, `name`, and `emulator`; an optional `command` is a nonempty list of argument strings with exactly one standalone `"{game}"` token. Unknown fields are rejected rather than silently ignored. The example `command` contains a placeholder core and cannot be used to launch a real emulator. The current code needs no downloaded dependencies or real games for its tests. For the ongoing work units, see [the feature log](odd/tasks/retrostation-app-foundation.md).

**Real process boundary:** `launch --system nds --game <copied-game-path> --confirm` requires a private `--config` file outside Git, an absolute existing emulator executable outside Git, and an existing game outside Git. It reuses the previewed arguments, starts the emulator **without a shell** in the executable's directory, and returns its exit code after it closes. This is not an OS sandbox: the emulator may write saves or config files. Use only your own profile and isolated game copy with a backup; never point `launch` at a game in this repository. The [test matrix](docs/test-matrix.md) distinguishes the earlier standalone melonDS trial from the later owner-observed app-driven launch and save reload.

## Boundaries

- Keep Windows 11 and existing files intact. No partitioning or OS installation without a reasoned decision and a verified independent backup.
- Do not commit games, disc images, BIOS/firmware, credentials, personal records, private saves, populated databases, or artwork without appropriate rights. The `.gitignore` helps with local folders; it is **not** a privacy guarantee. Inspect staged files before every commit.
- The Python core is the first implemented part of the app. pygame-ce is a first-prototype UI candidate, not a final toolkit decision; the SQLite catalog, Linux installation, public repository, and license remain open.

The [master plan](docs/RetroStation_Master_Plan.md) is the single reference copy in this repository. Update its dated status/history when decisions or real test results change; do not maintain a second copy here.
