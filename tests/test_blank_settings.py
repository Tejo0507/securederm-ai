"""An environment variable set to nothing behaves like one that is not set."""

import os
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def _evaluate(statement: str, **overrides: str) -> list[str]:
    """Run `statement` in a fresh interpreter, since settings are read on import."""
    done = subprocess.run(
        [sys.executable, "-c", statement],
        cwd=PROJECT_ROOT, env={**os.environ, **overrides},
        capture_output=True, text=True, check=True,
    )
    return done.stdout.splitlines()


def test_a_blank_sender_falls_back_to_the_smtp_user():
    assert _evaluate(
        "from config import settings as s; print(s.SMTP_FROM_ADDRESS); print(s.SMTP_PORT)",
        SMTP_FROM_ADDRESS="", SMTP_USER="mailer@example.com", SMTP_PORT="",
    ) == ["mailer@example.com", "587"]


def test_a_blank_database_url_uses_the_default_file():
    assert _evaluate(
        "from web_backend import database as d; print(d.DATABASE_URL.endswith('securederm.db'))",
        DATABASE_URL="",
    ) == ["True"]
