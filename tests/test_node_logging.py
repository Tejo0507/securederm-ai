"""A running hospital node says what it is doing."""

import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.federated

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def test_progress_messages_reach_the_console():
    # A fresh interpreter: pytest installs its own handlers on the root logger.
    done = subprocess.run(
        [sys.executable, "-c",
         "import logging; from hospital_node import client; client.configure_logging(); "
         "client.logger.info('progress marker'); "
         "client.HospitalClient('hospital_A').log.info('node marker'); "
         "logging.getLogger('opacus.validators').info('layer noise')"],
        cwd=PROJECT_ROOT, capture_output=True, text=True, check=True,
    )

    assert "[hospital_node] progress marker" in done.stderr
    assert "[node.hospital_A] node marker" in done.stderr
    assert "layer noise" not in done.stderr
