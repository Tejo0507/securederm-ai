"""The data generator's messages print on a Windows code page.

With output redirected to a file or pipe, Windows encodes it as cp1252, and one
character outside it used to crash the script after the first hospital.
"""

import io
import sys

from scripts.generate_mock_data import generate_hospital_dataset


def test_progress_prints_on_a_cp1252_stream(tmp_path, monkeypatch):
    raw = io.BytesIO()
    stream = io.TextIOWrapper(raw, encoding="cp1252")
    monkeypatch.setattr(sys, "stdout", stream)

    generate_hospital_dataset("hospital_A", images_per_class=1, output_dir=tmp_path)

    stream.flush()
    assert b"Generated 4 images for hospital_A" in raw.getvalue()
