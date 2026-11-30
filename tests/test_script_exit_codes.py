"""A script that could not do its job says so in its exit code.

run_demo (and any shell script or CI step) decides success by that code, and
these used to exit 0 after printing that there was nothing to work on.
"""

import pytest

from scripts import evaluate_global_model, plot_training_curve, predict_demo


class _Predictor:
    def predict(self, image):  # pragma: no cover - never reached
        raise AssertionError("an unreadable image must not be classified")


def test_evaluation_without_a_model_fails(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(evaluate_global_model, "CHECKPOINTS_DIR", tmp_path)

    assert evaluate_global_model.main() == 1
    assert "No saved model" in capsys.readouterr().err


def test_evaluation_without_the_dataset_fails(tmp_path, monkeypatch, capsys):
    (tmp_path / "global_model.pt").write_bytes(b"unused")
    monkeypatch.setattr(evaluate_global_model, "CHECKPOINTS_DIR", tmp_path)
    monkeypatch.setattr(evaluate_global_model, "KAGGLE_DATASET_DIR", tmp_path / "absent")

    assert evaluate_global_model.main() == 1
    assert "No dataset" in capsys.readouterr().err


@pytest.mark.parametrize("contents", [None, "[]"])
def test_plotting_without_metrics_fails(tmp_path, monkeypatch, contents):
    if contents is not None:
        (tmp_path / "round_metrics.json").write_text(contents)
    monkeypatch.setattr(plot_training_curve, "LOGS_DIR", tmp_path)

    assert plot_training_curve.main() == 1
    assert not (tmp_path / "federated_training.png").exists()


def test_prediction_without_a_model_fails(monkeypatch, capsys):
    def no_model():
        raise FileNotFoundError("No saved model found")

    monkeypatch.setattr(predict_demo, "WoundPredictor", no_model)

    assert predict_demo.predict_image("wound.png") == 1
    assert "No saved model" in capsys.readouterr().err


@pytest.mark.parametrize("contents", [None, b"not an image"])
def test_prediction_on_an_unreadable_image_fails(tmp_path, monkeypatch, capsys, contents):
    path = tmp_path / "wound.png"
    if contents is not None:
        path.write_bytes(contents)
    monkeypatch.setattr(predict_demo, "WoundPredictor", _Predictor)
    monkeypatch.setattr("sys.argv", ["predict_demo", str(path)])

    assert predict_demo.main() == 1
    assert "Cannot read" in capsys.readouterr().err


def test_prediction_without_an_image_or_dataset_fails(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(predict_demo, "KAGGLE_DATASET_DIR", tmp_path / "absent")
    monkeypatch.setattr("sys.argv", ["predict_demo"])

    assert predict_demo.main() == 1
    assert "pass an image path" in capsys.readouterr().err
