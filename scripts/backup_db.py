"""
Back up the SQLite database (safely, even while the server is running).

Uses sqlite3's online backup API rather than a plain file copy: WAL mode
(enabled by web_backend.database) means the live database can have
uncommitted data sitting in a separate -wal file, so a naive `cp
securederm.db backup.db` can silently produce a backup missing recent
writes, or in the worst case an inconsistent one. Connection.backup()
goes through SQLite itself and always produces a consistent snapshot.

Usage:
    python -m scripts.backup_db
    python -m scripts.backup_db --keep 14   # prune older backups, keep the 14 newest
    python -m scripts.backup_db --source /path/to/other.db
"""

import argparse
import glob
import os
import re
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

from web_backend.database import DATABASE_URL, sqlite_file

BACKUP_DIR = Path(__file__).resolve().parent.parent / "backups"


def _restrict(path: Path, mode: int) -> None:
    try:
        os.chmod(path, mode)
    except OSError:
        pass  # filesystems without POSIX permissions


def backup_database(source_path: Path, backup_dir: Path) -> Path:
    if not source_path.exists():
        raise FileNotFoundError(f"No database found at {source_path}")

    backup_dir.mkdir(parents=True, exist_ok=True)
    _restrict(backup_dir, 0o700)
    # Microsecond precision so two backups run in quick succession (e.g. a
    # script calling this twice in a test, or a tight manual retry) don't
    # collide on the same filename and silently overwrite one another.
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    dest_path = backup_dir / f"{source_path.stem}_{timestamp}{source_path.suffix}"

    source_conn = sqlite3.connect(str(source_path))
    try:
        dest_conn = sqlite3.connect(str(dest_path))
        try:
            # The snapshot holds emails and password hashes: owner-only,
            # applied before any data is written into it (no-op on Windows).
            _restrict(dest_path, 0o600)
            source_conn.backup(dest_conn)
        finally:
            dest_conn.close()
    except BaseException:
        # An empty or half-written file would pass for the newest backup, and
        # --keep would delete a good one to make room for it.
        dest_path.unlink(missing_ok=True)
        raise
    finally:
        source_conn.close()

    return dest_path


def prune_old_backups(backup_dir: Path, stem: str, keep: int) -> list[Path]:
    """Delete all but the `keep` most recent backups for this database
    (matched by filename stem plus the timestamp backup_database writes, so
    backing up two different databases into the same directory doesn't prune
    each other's history — even when one name extends the other, as
    "securederm" and "securederm_old" do).

    `keep` must be at least 1: 0 would delete the backup just taken.
    """
    if keep < 1:
        raise ValueError(f"keep must be at least 1 (got {keep}).")
    own_backup = re.compile(rf"{re.escape(stem)}_\d{{8}}T\d{{12}}Z(\..*)?")
    existing = sorted(
        (p for p in backup_dir.glob(f"{glob.escape(stem)}_*") if own_backup.fullmatch(p.name)),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    to_delete = existing[keep:]
    for path in to_delete:
        path.unlink()
    return to_delete


def _at_least_one(value: str) -> int:
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("must be at least 1")
    return number


def main() -> None:
    parser = argparse.ArgumentParser(description="Back up the SecureDerm AI SQLite database.")
    parser.add_argument(
        "--source", type=Path, default=None,
        help="Database file to back up (default: the SQLite file DATABASE_URL names).",
    )
    parser.add_argument(
        "--backup-dir", type=Path, default=BACKUP_DIR, help="Directory to write backups into."
    )
    parser.add_argument(
        "--keep",
        type=_at_least_one,
        default=None,
        help="If set, delete older backups beyond this many most-recent ones.",
    )
    args = parser.parse_args()
    # The database the backend is actually using, not just the default file:
    # a stale securederm.db would otherwise be backed up in its place.
    if args.source is None:
        args.source = sqlite_file(DATABASE_URL)
    if args.source is None:
        print(
            "Error: DATABASE_URL does not name a SQLite file; pass --source.", file=sys.stderr
        )
        sys.exit(1)

    try:
        dest = backup_database(args.source, args.backup_dir)
    except FileNotFoundError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)
    except (sqlite3.Error, OSError) as exc:
        print(f"Error: could not back up {args.source}: {exc}", file=sys.stderr)
        sys.exit(1)

    size_kb = dest.stat().st_size / 1024
    print(f"Backed up {args.source} -> {dest} ({size_kb:.1f} KB)")

    if args.keep is not None:
        deleted = prune_old_backups(args.backup_dir, args.source.stem, args.keep)
        for path in deleted:
            print(f"Pruned old backup: {path.name}")


if __name__ == "__main__":
    main()
