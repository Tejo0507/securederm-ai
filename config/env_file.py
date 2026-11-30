"""Load the project's .env file into the environment.

README.md and .env.example tell an operator to copy .env.example to .env and
fill it in, but only docker compose ever read that file: a service started with
``python -m ...`` ignored it, so its JWT_SECRET and SMTP settings had no effect.

Variables that are already set win over the file, and a blank entry (as most of
.env.example ships) is treated as not set.
"""

import os
from pathlib import Path

_DEFAULT_ENV_FILE = Path(__file__).resolve().parent.parent / ".env"


def _parse_line(line: str) -> tuple[str, str] | None:
    """(name, value) for a ``NAME=value`` line, else None."""
    line = line.strip()
    if line.startswith("#") or "=" not in line:
        return None
    name, value = line.split("=", 1)
    name = name.strip().removeprefix("export ").strip()
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        value = value[1:-1]
    else:
        value = value.split(" #", 1)[0].rstrip()   # trailing comment
    return (name, value) if name else None


def load_env_file(path: Path) -> list[str]:
    """Set the variables `path` defines; returns the names that were set."""
    try:
        text = path.read_text(encoding="utf-8-sig")   # Notepad writes a BOM
    except FileNotFoundError:
        return []
    loaded = []
    for line in text.splitlines():
        parsed = _parse_line(line)
        if parsed is None:
            continue
        name, value = parsed
        if value and name not in os.environ:
            os.environ[name] = value
            loaded.append(name)
    return loaded


def load_project_env() -> list[str]:
    """Load the .env at the repository root.

    SECUREDERM_ENV_FILE names a different file; set it to an empty string to
    load nothing (the test suite does, so a developer's own settings cannot
    change test results or send real email).
    """
    override = os.getenv("SECUREDERM_ENV_FILE")
    if override == "":
        return []
    return load_env_file(Path(override) if override else _DEFAULT_ENV_FILE)
