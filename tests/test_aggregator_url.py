"""The address clients use to reach the aggregator."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent


@pytest.mark.parametrize("host, url", [
    ("127.0.0.1", "http://127.0.0.1:8000"),
    ("aggregator", "http://aggregator:8000"),
    ("0.0.0.0", "http://127.0.0.1:8000"),
    ("::", "http://[::1]:8000"),
    ("::1", "http://[::1]:8000"),
])
def test_the_url_is_one_a_client_can_connect_to(host, url):
    done = subprocess.run(
        [sys.executable, "-c", "from config import settings; print(settings.AGGREGATOR_URL)"],
        cwd=PROJECT_ROOT,
        env={**os.environ, "AGGREGATOR_HOST": host, "AGGREGATOR_PORT": "8000"},
        capture_output=True, text=True, check=True,
    )
    assert done.stdout.strip() == url
