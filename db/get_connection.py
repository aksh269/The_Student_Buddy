from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Dict

import chromadb
from chromadb.config import Settings


LFS_POINTER_HEADER = b"version https://git-lfs.github.com/spec/v1"
RECOVERY_HINT = (
    "Restore the tracked Chroma files with `git lfs pull` from the UniAsist "
    "repo, or rebuild the database if the LFS content is unavailable."
)

_CLIENT_CACHE: Dict[str, chromadb.ClientAPI] = {}


class ChromaDatabaseError(RuntimeError):
    """Raised when the local Chroma persistence directory is unusable."""


def _is_lfs_pointer_file(path: Path) -> bool:
    if not path.is_file():
        return False

    try:
        with path.open("rb") as handle:
            return handle.read(len(LFS_POINTER_HEADER)).startswith(LFS_POINTER_HEADER)
    except OSError:
        return False


def _validate_sqlite_database(sqlite_path: Path) -> None:
    try:
        with sqlite3.connect(f"file:{sqlite_path}?mode=ro", uri=True) as connection:
            connection.execute("PRAGMA quick_check;").fetchone()
    except sqlite3.Error as exc:
        raise ChromaDatabaseError(
            f"Chroma database file '{sqlite_path}' is not a readable SQLite database. "
            f"{RECOVERY_HINT}"
        ) from exc


def _validate_chroma_persist_dir(persist_dir: Path) -> None:
    if not persist_dir.exists():
        raise ChromaDatabaseError(
            f"Chroma persist directory '{persist_dir}' does not exist. {RECOVERY_HINT}"
        )

    pointer_files = [
        str(path.relative_to(persist_dir))
        for path in persist_dir.rglob("*")
        if _is_lfs_pointer_file(path)
    ]
    if pointer_files:
        formatted = ", ".join(pointer_files)
        raise ChromaDatabaseError(
            "The local Chroma store still contains Git LFS pointer files: "
            f"{formatted}. {RECOVERY_HINT}"
        )

    sqlite_path = persist_dir / "chroma.sqlite3"
    if not sqlite_path.exists():
        raise ChromaDatabaseError(
            f"Chroma SQLite file '{sqlite_path}' is missing. {RECOVERY_HINT}"
        )

    _validate_sqlite_database(sqlite_path)


def get_chroma_client(
    persist_dir: str = "UniAsist/db/chroma_db",
) -> chromadb.ClientAPI:
    """
    Returns a persistent ChromaDB client using a singleton cache to prevent
    system eviction and KeyError on repeated requests.
    """
    persist_path = Path(persist_dir).resolve()
    persist_path.parent.mkdir(parents=True, exist_ok=True)
    _validate_chroma_persist_dir(persist_path)

    path_key = str(persist_path)

    # Check cached client
    if path_key in _CLIENT_CACHE:
        client = _CLIENT_CACHE[path_key]
        try:
            client.heartbeat()
            return client
        except Exception:
            _CLIENT_CACHE.pop(path_key, None)

    client = chromadb.PersistentClient(
        path=path_key,
        settings=Settings(
            anonymized_telemetry=False
        )
    )
    _CLIENT_CACHE[path_key] = client
    return client
