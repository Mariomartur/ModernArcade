# Sprint 0 — Safe starting point

**Outcome:** a repeatable, non-destructive diagnosis, a protected-data plan, and a documented choice for the first hardware test. This checklist coordinates sections 8–11 of the [master plan](RetroStation_Master_Plan.md); it does not replace them. Development of the own app's read-only Python core may proceed in parallel, without installing emulators or changing the ASUS.

## Current evidence (updated December 22, 2026)

- [x] Local Git repository exists on `main`; `README.md` and `.gitattributes` were already tracked in an initial commit. The master's October 17 entry saying Git was not initialized is historical; its October 22 update reflects the current local state.
- [x] Record the owner's Windows 11 first-prototype platform choice in [ADR-001](decisions/ADR-001-platform-and-frontend.md); the own-app UI technology and final OS remain undecided.
- [X] Choose one legal, available homebrew/free/owned test title and document its provenance without adding the game to Git.
- [ ] Decide remote visibility and license **before** any publication. A local `origin` tracking reference does not establish whether a remote is safe or public; no remote action is part of this checklist.

## Run the diagnosis

1. On the ASUS in Windows, use the **read-only** PowerShell inventory commands in master-plan section 10 (S0-01). Do not run the obsolete `git init` instructions: this repository is already initialized.
2. Summarize only non-sensitive observations from the diagnosis. Redact serial numbers, full personal paths, accounts, tokens, and game files. An unavailable tool is not evidence of faulty hardware.
3. Record where the originals and the independent backup live **without recording private paths in Git**. Test backup recovery on a harmless representative file before claiming verification. Do not move originals or modify partitions to make a checklist pass.
4. Follow the Windows 11 first-prototype choice in ADR-001. Controller navigation and return have owner-observed evidence, and the owner has subsequently confirmed the requested validation and a stable session; see the test matrix for evidence limits. Choosing this platform does not authorize OS changes or a final GUI toolkit.
5. Before staging changes, inspect `git status --short --untracked-files=all`; inspect the staged names and contents before committing. Ignore rules cannot prevent forced additions or files placed in unexpected directories.

## Exit check

- [ ] Diagnosis can be repeated safely and the inventory is current.
- [ ] Data-protection status is explicit; a verified independent backup precedes any risky system experiment.
- [x] The first-prototype platform is recorded; controller behavior and subsequent validation/stability have owner-reported evidence. The independent backup remains pending.
- [ ] Repository documentation contains no protected/private material.

**Next development slice:** close the catalog browser filters and keep the evidence current. The TOML catalog and controller interfaces already exist; SQLite, artwork and the final UI remain future work. The owner reports the requested validation and a stable session, following the offline/stability discussion; this does not complete the entire milestone or verify an independent backup. See the [test matrix](test-matrix.md) and master plan's phase 1 and milestone 1.
