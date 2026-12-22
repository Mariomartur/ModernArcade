"""Validated, catalog-bound preferences; never modify a catalog or open a game."""

import json
import os
from pathlib import Path
import tempfile

from .profiles import ConfigError


def _valid_id(value):
    if (not isinstance(value, str) or not value.strip() or value != value.strip()
            or any(char in value for char in "\t\r\n")):
        return False
    try:
        value.encode("utf-8")
    except UnicodeError:
        return False
    return True


def _unique_object(pairs):
    document = dict(pairs)
    if len(document) != len(pairs):
        raise ValueError("Duplicate favorites field")
    return document


def load_favorites(path: Path, catalog: Path) -> frozenset[str]:
    """An absent file is an empty set, not permission to repair invalid preferences."""
    if path.resolve() == catalog.resolve():
        raise ConfigError("Favorites must use a separate file from the catalog")
    if path.is_symlink():
        raise ConfigError("Favorites file must not be a symbolic link")
    try:
        raw = path.read_bytes()
    except FileNotFoundError:
        return frozenset()
    except OSError as error:
        raise ConfigError(f"Cannot read favorites: {error}") from error
    try:
        document = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_object)
    except (UnicodeError, ValueError) as error:
        raise ConfigError(f"Cannot read favorites: {error}") from error
    if (not isinstance(document, dict) or set(document) != {"version", "catalog", "games"}
            or type(document["version"]) is not int or document["version"] != 1):
        raise ConfigError("Invalid favorites document")
    if document["catalog"] != str(catalog.resolve()):
        raise ConfigError("Favorites belong to a different catalog")
    identifiers = document["games"]
    if (not isinstance(identifiers, list) or not all(_valid_id(item) for item in identifiers)
            or len(set(identifiers)) != len(identifiers)):
        raise ConfigError("Invalid favorite game IDs")
    return frozenset(identifiers)


def toggle_favorite(path: Path, catalog: Path, identifier: str) -> frozenset[str]:
    """Persist one toggle before returning its new state; single-writer operation."""
    if not _valid_id(identifier):
        raise ConfigError("Invalid favorite game ID")
    identifiers = load_favorites(path, catalog) ^ {identifier}
    candidate = (json.dumps({"version": 1, "catalog": str(catalog.resolve()),
                             "games": sorted(identifiers)}, ensure_ascii=False) + "\n").encode("utf-8")
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="wb", dir=path.parent, prefix=".favorites-",
                                         delete=False) as output:
            temporary = Path(output.name)
            output.write(candidate)
            output.flush()
            os.fsync(output.fileno())
        os.replace(temporary, path)
    except OSError as error:
        if temporary is not None:
            try:
                temporary.unlink(missing_ok=True)
            except OSError as cleanup_error:
                raise ConfigError(f"Cannot update favorites: {error}; cannot clean temporary: {cleanup_error}") from error
        raise ConfigError(f"Cannot update favorites: {error}") from error
    return frozenset(identifiers)
