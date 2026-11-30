"""Without --source, the backup copies the database the backend is using."""

import sqlite3
from pathlib import Path

import pytest

from scripts import backup_db
from web_backend.database import sqlite_file


def _run(monkeypatch, tmp_path, database_url):
    monkeypatch.setattr(backup_db, "DATABASE_URL", database_url)
    monkeypatch.setattr(
        "sys.argv", ["backup_db", "--backup-dir", str(tmp_path / "backups")]
    )
    backup_db.main()


def test_the_configured_database_is_backed_up(tmp_path, monkeypatch):
    source = tmp_path / "configured.db"
    con = sqlite3.connect(source)
    con.execute("CREATE TABLE marker (value TEXT)")
    con.execute("INSERT INTO marker VALUES ('configured')")
    con.commit()
    con.close()

    _run(monkeypatch, tmp_path, f"sqlite:///{source}")

    (backup,) = (tmp_path / "backups").glob("configured_*.db")
    con = sqlite3.connect(backup)
    assert con.execute("SELECT value FROM marker").fetchall() == [("configured",)]
    con.close()


@pytest.mark.parametrize("url", ["postgresql://db.example/securederm", "sqlite://"])
def test_a_database_that_is_not_a_file_needs_a_source(tmp_path, monkeypatch, capsys, url):
    with pytest.raises(SystemExit) as exc:
        _run(monkeypatch, tmp_path, url)

    assert exc.value.code == 1
    assert "--source" in capsys.readouterr().err
    assert not (tmp_path / "backups").exists()


@pytest.mark.parametrize("url, path", [
    ("sqlite:////app/data/securederm.db", Path("/app/data/securederm.db")),
    ("sqlite:///relative.db", Path("relative.db")),
    ("sqlite:///:memory:", None),
])
def test_sqlite_file(url, path):
    assert sqlite_file(url) == path
