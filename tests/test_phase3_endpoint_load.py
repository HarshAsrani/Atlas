"""The deployed-path load must stop on active-decision drift."""

from scripts import phase3_endpoint_load as load
from scripts.phase3_endpoint_load import active_preflight, prevalence_scenarios


def test_active_preflight_requires_score_and_decision_parity(tmp_path):
    trace = tmp_path / "data/results/dev_phase3_router_trace.csv"
    trace.parent.mkdir(parents=True)
    trace.write_text("id,encoder_score\nA,0.9\nB,0.7\n")
    report = {
        "rows": [
            {"id": "A", "http_status": 200, "active_status": "alert", "encoder_score": 0.9},
            {"id": "B", "http_status": 200, "active_status": "clear", "encoder_score": 0.7},
        ]
    }
    assert active_preflight(tmp_path, report, 0.8, 1e-5)["passed"]
    report["rows"][1]["active_status"] = "alert"
    assert active_preflight(tmp_path, report, 0.8, 1e-5)["decision_flip_ids"] == ["B"]
    report["rows"][1]["active_status"] = "clear"
    report["rows"][1]["encoder_score"] = 0.701
    assert not active_preflight(tmp_path, report, 0.8, 1e-5)["passed"]


def test_prevalence_scenarios_use_fixed_cohorts():
    report = {
        "rows": [
            {"http_status": 200, "elapsed_ms": 100.0, "judge_requested": True} for _ in range(200)
        ]
        + [{"http_status": 200, "elapsed_ms": 10.0, "judge_requested": False} for _ in range(100)]
    }
    one_percent = prevalence_scenarios(report)["0.01"]
    assert one_percent["mean_end_to_end_ms"] == 10.9
    assert one_percent["judge_share"] == 0.01


def test_pass_stops_after_first_failed_serial_request(monkeypatch):
    sent = []

    def fail(_client, _url, _path, row, _plan_hash, _label):
        sent.append(row[0])
        return {"id": row[0], "http_status": 503, "elapsed_ms": 10.0}

    monkeypatch.setattr(load, "request", fail)
    report = load.pass_report(
        None,
        "url",
        "d028",
        [(str(i), "name") for i in range(300)],
        "serial",
        "hash",
        900,
        22528,
    )
    assert sent == ["0"]
    assert (report["offered"], report["errors"], report["stop_reason"]) == (
        1,
        1,
        "request_error",
    )


def test_pass_stops_after_shadow_failure(monkeypatch):
    sent = []

    def unresolved(_client, _url, _path, row, _plan_hash, _label):
        sent.append(row[0])
        return {
            "id": row[0],
            "http_status": 200,
            "elapsed_ms": 10.0,
            "shadow_status": "unresolved",
        }

    monkeypatch.setattr(load, "request", unresolved)
    report = load.pass_report(
        None,
        "url",
        "qwen_3epoch_shadow",
        [(str(i), "name") for i in range(300)],
        "serial",
        "hash",
        900,
        22528,
    )
    assert sent == ["0"]
    assert (report["offered"], report["shadow_unresolved"], report["stop_reason"]) == (
        1,
        1,
        "shadow_unresolved",
    )
