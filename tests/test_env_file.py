"""The services read the .env file the README tells an operator to create."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

from config.env_file import load_env_file

PROJECT_ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def clean_env(monkeypatch):
    """Names these tests use, unset before and restored after."""
    names = ["ENVF_A", "ENVF_B", "ENVF_C", "ENVF_D", "ENVF_E", "ENVF_F"]
    for name in names:
        monkeypatch.setenv(name, "placeholder")
        monkeypatch.delenv(name)
    yield monkeypatch
    for name in names:
        os.environ.pop(name, None)


def _write(tmp_path, text, encoding="utf-8"):
    path = tmp_path / ".env"
    path.write_text(text, encoding=encoding)
    return path


def test_values_are_loaded(tmp_path, clean_env):
    path = _write(tmp_path, "# a comment\n\nENVF_A=plain\nexport ENVF_B = spaced \n")

    assert load_env_file(path) == ["ENVF_A", "ENVF_B"]
    assert os.environ["ENVF_A"] == "plain"
    assert os.environ["ENVF_B"] == "spaced"


def test_quotes_and_trailing_comments(tmp_path, clean_env):
    path = _write(tmp_path, 'ENVF_C="keeps # this"\nENVF_D=value # not this\nENVF_E=a=b#c\n')

    load_env_file(path)

    assert os.environ["ENVF_C"] == "keeps # this"
    assert os.environ["ENVF_D"] == "value"
    assert os.environ["ENVF_E"] == "a=b#c"


def test_blank_entries_stay_unset(tmp_path, clean_env):
    path = _write(tmp_path, "ENVF_A=\nENVF_B=''\nnot a setting\n")

    assert load_env_file(path) == []
    assert "ENVF_A" not in os.environ
    assert "ENVF_B" not in os.environ


def test_the_real_environment_wins(tmp_path, clean_env):
    clean_env.setenv("ENVF_A", "from-the-shell")

    assert load_env_file(_write(tmp_path, "ENVF_A=from-the-file\n")) == []
    assert os.environ["ENVF_A"] == "from-the-shell"


def test_a_byte_order_mark_does_not_hide_the_first_name(tmp_path, clean_env):
    load_env_file(_write(tmp_path, "ENVF_F=first\n", encoding="utf-8-sig"))

    assert os.environ["ENVF_F"] == "first"


def test_a_missing_file_is_fine(tmp_path):
    assert load_env_file(tmp_path / "absent") == []


@pytest.mark.parametrize("module", ["config.settings", "web_backend.database"])
def test_importing_a_service_module_applies_the_file(tmp_path, module):
    database = f"sqlite:///{(tmp_path / 'from-env-file.db').as_posix()}"
    path = _write(tmp_path, f"DATABASE_URL={database}\nFRONTEND_URL=https://from.env.test\n")
    env = {k: v for k, v in os.environ.items() if k not in ("DATABASE_URL", "FRONTEND_URL")}
    env["SECUREDERM_ENV_FILE"] = str(path)

    done = subprocess.run(
        [sys.executable, "-c",
         f"import {module}, os; print(os.environ['DATABASE_URL']); "
         "print(os.environ['FRONTEND_URL'])"],
        cwd=PROJECT_ROOT, env=env, capture_output=True, text=True, check=True,
    )

    assert done.stdout.splitlines() == [database, "https://from.env.test"]
