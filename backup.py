#!/usr/bin/env python3
"""Create a SQLite snapshot and avatar-file backup for Figura Unchained.

SQLite is captured with its online backup API. Avatar files are copied
separately, so stop avatar writes during backup when cross-file consistency
is required. Treat the resulting archive as sensitive account data.
"""
import argparse
import os
import shutil
import sqlite3
import sys
import tarfile
import tempfile
from datetime import datetime, timezone
from pathlib import Path

try:
    from dotenv import load_dotenv
except ImportError:
    load_dotenv = None

ROOT = Path(__file__).resolve().parent


def create_backup(destination: Path) -> Path:
    if load_dotenv is not None:
        load_dotenv(ROOT / ".env")

    data_dir = ROOT / "data"
    database = data_dir / "users.db"
    jwt_secret = data_dir / ".jwt_secret"
    avatar_dir = Path(os.environ.get("AVATAR_DIR", "data/avatars"))
    if not avatar_dir.is_absolute():
        avatar_dir = ROOT / avatar_dir

    if not database.is_file():
        raise FileNotFoundError(f"SQLite database not found: {database}")

    destination.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    archive_path = destination / f"figura-backup-{timestamp}.tar.gz"

    with tempfile.TemporaryDirectory(prefix="figura-backup-") as temp:
        staging = Path(temp)
        staged_data = staging / "data"
        staged_data.mkdir()

        # sqlite3 backup() includes committed WAL data and is safer than
        # copying the live database file while the service is running.
        source = sqlite3.connect(database.resolve().as_uri() + "?mode=ro", uri=True)
        target = sqlite3.connect(staged_data / "users.db")
        try:
            source.backup(target)
        finally:
            target.close()
            source.close()

        if avatar_dir.is_dir():
            shutil.copytree(avatar_dir, staged_data / "avatars", symlinks=True)
        else:
            (staged_data / "avatars").mkdir()

        if jwt_secret.is_file():
            shutil.copy2(jwt_secret, staged_data / ".jwt_secret")

        temp_archive = staging / archive_path.name
        with tarfile.open(temp_archive, "w:gz") as archive:
            archive.add(staged_data, arcname="data")

        os.replace(temp_archive, archive_path)
        try:
            os.chmod(archive_path, 0o600)
        except OSError:
            pass

    return archive_path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "destination",
        nargs="?",
        default="backups",
        help="directory for backup archives (default: ./backups)",
    )
    args = parser.parse_args()
    try:
        archive = create_backup(Path(args.destination).expanduser().resolve())
    except Exception as exc:
        print(f"Backup failed: {exc}", file=sys.stderr)
        return 1
    print(f"Backup created: {archive}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
