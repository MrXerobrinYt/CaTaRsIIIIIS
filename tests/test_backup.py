import os
import sqlite3
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import backup


class BackupTests(unittest.TestCase):
    def test_backup_contains_consistent_database_avatar_and_jwt_secret(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "project"
            data = root / "data"
            avatars = data / "avatars"
            destination = Path(temp) / "backups"
            avatars.mkdir(parents=True)
            (avatars / "avatar.nbt").write_bytes(b"avatar-data")
            (data / ".jwt_secret").write_text("test-signing-secret", encoding="utf-8")
            database = data / "users.db"
            connection = sqlite3.connect(database)
            connection.execute("CREATE TABLE sample (value TEXT)")
            connection.execute("INSERT INTO sample VALUES ('committed-in-wal')")
            connection.commit()
            connection.execute("PRAGMA journal_mode=WAL")
            connection.close()

            with patch.object(backup, "ROOT", root), patch.dict(
                os.environ, {"AVATAR_DIR": "data/avatars"}
            ):
                archive_path = backup.create_backup(destination)

            self.assertTrue(archive_path.is_file())
            with tarfile.open(archive_path, "r:gz") as archive:
                names = set(archive.getnames())
                self.assertIn("data/users.db", names)
                self.assertIn("data/avatars/avatar.nbt", names)
                self.assertIn("data/.jwt_secret", names)
                extracted = Path(temp) / "extracted"
                archive.extractall(extracted, filter="data")
            restored = sqlite3.connect(extracted / "data" / "users.db")
            try:
                value = restored.execute("SELECT value FROM sample").fetchone()[0]
            finally:
                restored.close()
            self.assertEqual(value, "committed-in-wal")
            self.assertEqual(
                (extracted / "data" / "avatars" / "avatar.nbt").read_bytes(),
                b"avatar-data",
            )


if __name__ == "__main__":
    unittest.main()
