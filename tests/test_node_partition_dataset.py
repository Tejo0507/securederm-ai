"""--partition must not quietly train on some other dataset."""

import pytest

from hospital_node import client as client_module

pytestmark = pytest.mark.federated


def test_a_missing_shared_dataset_stops_the_node(tmp_path, monkeypatch, caplog):
    built = []
    # Reconfiguring the root logger would detach caplog's handler.
    monkeypatch.setattr(client_module, "configure_logging", lambda: None)
    monkeypatch.setattr(client_module, "KAGGLE_DATASET_DIR", tmp_path / "absent")
    monkeypatch.setattr(client_module, "HospitalClient", lambda **kwargs: built.append(kwargs))
    monkeypatch.setattr(
        "sys.argv", ["client", "--node", "hospital_A", "--partition", "0"]
    )

    with pytest.raises(SystemExit) as exc:
        client_module.main()

    assert exc.value.code == 1
    assert built == []
    assert "--partition needs the shared dataset" in caplog.text
