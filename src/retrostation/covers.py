"""Opt-in, read-only local cover lookup for the preview browser."""

from pathlib import Path
import re

from .profiles import ConfigError


_SAFE_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]*\Z", re.ASCII)


def cover_root(directory: Path) -> Path:
    """Resolve an explicitly selected existing directory against the current working directory."""
    try:
        root = directory.resolve()
        if root.is_dir():
            return root
    except (OSError, RuntimeError):
        pass
    raise ConfigError("Covers must be an existing directory")


def cover_path(root: Path, identifier: str) -> Path | None:
    """First existing lowercase extension inside root; unsafe IDs have no cover."""
    if not _SAFE_ID.fullmatch(identifier):
        return None
    for extension in ("png", "jpg", "jpeg"):
        candidate = root / f"{identifier}.{extension}"
        try:
            resolved = candidate.resolve()
            resolved.relative_to(root)
            if resolved.is_file():
                return resolved
        except (OSError, RuntimeError, ValueError):
            continue
    return None
