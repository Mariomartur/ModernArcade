# Library split console browser
Implement the selected `design/console-home/02-library-split.html` in the existing Python/pygame preview browser; the other two artboards remain alternatives.
Branch: `feat/library-split` from `087eccd`. No game/emulator/save changes or publication. Engram mirror unavailable: no callable memory tools.

## Specs

1. S1 — "Me quedo con el library split, creo que es un menú muy funcional en el que puedes moverte entre consola y juegos con mucha facilidad y es lo que me gusta priorizar, vamos con ello"
2. S2 — "cuando hagamos el front quiero que se quede más bonito rollo los menús de consolas como la R36s"

## Tasks

- T1 (S1-S2) — parent; in progress: bind the chosen artboard, preserve alternatives, and record the implementation boundaries. Commit: pending.
- T2 (S1) — bounded writer; pending: pure sidebar/title focus transitions with regression tests and unchanged legacy paths until integration. Commit: pending.
- T3 (S1-S2) — bounded writer; pending: split sidebar/list/persistent-details rendering with layout and image-boundary tests. Commit: pending.
- T4 (S1-S2) — bounded writer; pending: integrate the selected default UI, local controls, filter keyboard, favorites, cover cache and preview; update help/docs and relevant tests. Commit: pending.
- T5 (S1-S2) — parent plus risk-gated independent verifier; pending: functional suite, actual pygame rendering and owner game-free controller trial, then documentation closeout. Commit: pending.

## Log

- L1 — User request verbatim: Me quedo con el library split, creo que es un menú muy funcional en el que puedes moverte entre consola y juegos con mucha facilidad y es lo que me gusta priorizar, vamos con ello
- L2 — Prior user direction verbatim: Que se puede hacer para solucionar este problema? Porque yo quiero que se vean las portadas, de hecho cuando hagamos el front quiero que se quede más bonito rollo los menús de consolas como la R36s
- L3 — Design handoff selected `design/console-home/02-library-split.html` (Library split); status is in_progress. `01-console-shelf.html` and `03-cover-gallery.html` are alternatives, not selected implementations. All use original illustrative SVGs, not the owner's private artwork.
- L4 — Existing browser is preview-only. Catalog metadata, search drafts, persistent favorites, canonical cover containment and image normalization already exist. Preserve these boundaries; no emulator configuration, executable launch, save writes, dependency installations, PR, push or merge is authorized by this feature.
- L5 — Integration choice: replace the current preview browser's default presentation, not introduce a parallel browser. Persistent details follow the selected game; Cross opens existing wrapped/scrollable JSON argv preview, Circle returns to that same game. Left/right switch sidebar/title focus; vertical navigation wraps within the focused group. Keep the global pygame_input mapper unchanged for other menus.
- L6 — Compatibility checks: preserve existing CLI flags and preflight, read-only/no-image-I/O behavior without --covers, atomic favorite behavior, no-match filter recovery, blank new title drafts, active F2-to-Options draft preservation, and safe cover-path resolution. Filter application and favorites-view rebuilding retain their deliberate selection-reset behavior unless a later user decision changes it.
- L7 — Baseline: covers commit `087eccd`; 100 tests ran (99 passed, one real-symlink creation test skipped due Windows permissions). Independent cover guard/image-normalization verification and actual pygame synthetic-image checks passed; owner approved both synthetic and supplied cover display. These are historical baseline checks, not proof of this new UI.
- L8 — Implementation units target roughly 400 authored changed lines, with tests/docs accompanying behavior. Any shared-state regression risk is item 3 and requires an independent verifier; cover guard item 2 is not being changed. Native assessment/review is per work-unit commit, not the accumulated branch. Functional checks remain necessary regardless of native review.
