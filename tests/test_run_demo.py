"""Tests for the orchestration helpers in scripts/run_demo.py."""

import subprocess

import pytest
import requests

from scripts import run_demo


class _Response:
    status_code = 200


class _FakeProcess:
    def __init__(self, exit_code):
        self.exit_code = exit_code

    def wait(self, timeout=None):
        return self.exit_code

    def terminate(self):
        pass

    def kill(self):
        pass


class TestMain:
    @pytest.fixture
    def pipeline(self, monkeypatch):
        """Fake subprocesses; returns a setter for the two clients' exit codes
        and the list of follow-up scripts (evaluate / plot / predict) that ran."""
        state = {"codes": [0, 0]}
        follow_ups: list = []
        spawned: list = []

        def fake_popen(command, **kwargs):
            # First process is the aggregator, then hospital_A, then hospital_B.
            code = 0 if not spawned else state["codes"][len(spawned) - 1]
            spawned.append(command)
            return _FakeProcess(code)

        def fake_run(command, **kwargs):
            follow_ups.append(command)
            return subprocess.CompletedProcess(command, 0)

        monkeypatch.setattr(run_demo.subprocess, "Popen", fake_popen)
        monkeypatch.setattr(run_demo.subprocess, "run", fake_run)
        monkeypatch.setattr(run_demo, "wait_for_server", lambda url: True)
        monkeypatch.setattr(run_demo, "server_already_running", lambda url: False)
        monkeypatch.setattr(
            run_demo, "save_round_metrics",
            lambda url, token="": [{"round": 1, "num_nodes": 2, "avg_loss": 1.0}],
        )
        monkeypatch.setattr(run_demo, "save_global_model", lambda url, token="": True)

        def set_client_codes(a, b):
            state["codes"] = [a, b]

        return set_client_codes, follow_ups

    def test_a_clean_run_exits_zero_and_runs_the_follow_up_steps(self, pipeline, capsys):
        _, follow_ups = pipeline

        assert run_demo.main() == 0

        assert len(follow_ups) == 3
        assert "Demo Complete" in capsys.readouterr().out

    def test_a_failed_client_fails_the_demo_instead_of_reporting_success(self, pipeline, capsys):
        set_client_codes, follow_ups = pipeline
        set_client_codes(0, 1)

        assert run_demo.main() == 1

        # Evaluating and demoing a model that never finished training would
        # present stale or untrained results as the outcome of this run.
        assert follow_ups == []
        assert "Demo Complete" not in capsys.readouterr().out

    def test_a_model_that_cannot_be_saved_fails_the_demo(self, pipeline, monkeypatch, capsys):
        _, follow_ups = pipeline
        monkeypatch.setattr(run_demo, "save_global_model", lambda url, token="": False)

        assert run_demo.main() == 1

        assert follow_ups == []
        assert "Demo Complete" not in capsys.readouterr().out

    def test_missing_metrics_fail_the_demo(self, pipeline, monkeypatch, capsys):
        monkeypatch.setattr(run_demo, "save_round_metrics", lambda url, token="": [])

        assert run_demo.main() == 1

        assert "Demo Complete" not in capsys.readouterr().out

    def test_a_failing_follow_up_step_fails_the_demo(self, pipeline, monkeypatch, capsys):
        ran = []

        def failing_evaluation(command, **kwargs):
            ran.append(command[-1])
            code = 1 if command[-1] == "scripts.evaluate_global_model" else 0
            return subprocess.CompletedProcess(command, code)

        monkeypatch.setattr(run_demo.subprocess, "run", failing_evaluation)

        assert run_demo.main() == 1

        assert len(ran) == 3, "later steps still run"
        assert "Demo Complete" not in capsys.readouterr().out

    def test_an_aggregator_that_never_starts_exits_nonzero(self, pipeline, monkeypatch):
        monkeypatch.setattr(run_demo, "wait_for_server", lambda url: False)

        assert run_demo.main() == 1

    def test_a_port_already_in_use_stops_the_demo_before_anything_starts(
        self, pipeline, monkeypatch
    ):
        started = []
        monkeypatch.setattr(run_demo, "server_already_running", lambda url: True)
        monkeypatch.setattr(
            run_demo.subprocess, "Popen", lambda command, **kwargs: started.append(command)
        )

        assert run_demo.main() == 1

        assert started == []


@pytest.mark.parametrize("outcome, running", [
    (_Response(), True),
    (requests.ReadTimeout("slow"), True),
    (requests.ConnectionError(), False),
])
def test_server_already_running(monkeypatch, outcome, running):
    def fake_get(url, timeout):
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    monkeypatch.setattr(run_demo.requests, "get", fake_get)

    assert run_demo.server_already_running("http://aggregator.test") is running


class TestWaitForServer:
    def test_survives_a_read_timeout_while_the_server_warms_up(self, monkeypatch):
        # A server that has bound its port but is still loading the model
        # answers slowly: requests raises ReadTimeout, which is not a
        # ConnectionError, and used to crash the whole demo.
        outcomes = iter([requests.ReadTimeout("slow"), requests.ConnectionError(), _Response()])

        def fake_get(url, timeout):
            outcome = next(outcomes)
            if isinstance(outcome, Exception):
                raise outcome
            return outcome

        monkeypatch.setattr(run_demo.requests, "get", fake_get)
        monkeypatch.setattr(run_demo.time, "sleep", lambda seconds: None)

        assert run_demo.wait_for_server("http://aggregator.test", timeout=30) is True

    def test_gives_up_after_the_timeout(self, monkeypatch):
        def never_ready(url, timeout):
            raise requests.ReadTimeout("slow")

        clock = iter(range(0, 1000))
        monkeypatch.setattr(run_demo.requests, "get", never_ready)
        monkeypatch.setattr(run_demo.time, "sleep", lambda seconds: None)
        monkeypatch.setattr(run_demo.time, "time", lambda: next(clock))

        assert run_demo.wait_for_server("http://aggregator.test", timeout=5) is False
