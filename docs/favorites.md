# Store favorites separately from the catalog

Favorites are private preferences, not catalog metadata. The `retrostation.favorites` module binds a JSON file to one canonical catalog path and stores game IDs; it never opens games or edits the catalog.

## Storage contract

| Case | Behavior |
| --- | --- |
| Preference file absent | Empty favorites; reading creates nothing. The parent directory must already exist before saving. |
| First successful toggle | Creates the preference file. Later toggles add or remove one ID. |
| Catalog identity differs | Reject without replacing the file; use a different file for each catalog. |
| Invalid UTF-8, JSON (including duplicate fields), schema or IDs | Reject instead of repairing or overwriting. |
| A game disappears from the catalog | Retain its stored ID; it simply has no visible match until reintroduced. |
| Failed write, fsync or replacement | Keep the prior destination bytes and report the failure; attempt to remove only the operation's own temporary file. |

Version 1 has exactly `version` (integer 1), `catalog` (canonical catalog path), and `games` (unique UTF-8-encodable, nonempty string IDs without leading/trailing whitespace or tabs/newlines). The catalog file itself and symbolic-link preference files are refused as destinations. Writes use a same-directory temporary file, flush/fsync and replacement; callers update visible state only after success.

## Boundaries

- Use a separate private file and existing directory outside Git; absolute catalog paths can identify local/private locations. Never stage populated preferences.
- The format binds to the catalog location, not its contents: adding titles does not invalidate favorites, but moving a catalog requires a separate preference file. No automatic relocation or migration is performed.
- This is a single-writer preference operation, not a concurrent database or an OS sandbox. Atomic replacement does not promise conflict handling or power-loss durability of directory metadata.
- Restore malformed preferences from your own backup or select a separate destination; the app does not silently reset them.

## Verify

Run `.venv/Scripts/python.exe -B -m unittest discover -s tests -p test_favorites.py -v` from Git Bash. Tests use synthetic IDs and files, including injected fsync/replace failures, never games or emulators.

See the [README](../README.md) for browser usage.
