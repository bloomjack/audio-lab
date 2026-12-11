import json

import numpy as np

from audio_lab.cli import main
from audio_lab.signals.generate import sine
from audio_lab.storage.records import write_pcm32


def test_cli_analyze_raw_pcm(tmp_path, capsys):
    fs, n = 44100.0, 65536
    f0 = 1365 * fs / n
    x = sine(n, fs, f0, 0.5)
    pcm = tmp_path / "tone.pcm32"
    write_pcm32(pcm, x)
    code = main(
        [
            "analyze",
            "--pcm",
            str(pcm),
            "--fs",
            str(fs),
            "--f0",
            str(f0),
            "--band-hi",
            "20000",
        ]
    )
    assert code == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["kind"] == "analysis"
    assert abs(payload["measurement"]["harmonics"]["fundamental_dbfs_peak"] + 6.0206) < 0.02
    assert payload["measurement"]["noise"]["rms"] >= 0.0


def test_cli_plan_writes_scenario(tmp_path, capsys):
    out = tmp_path / "plan.json"
    code = main(
        [
            "plan",
            "--profile",
            "sonata-cosmos",
            "--sample-rates",
            "176400",
            "--allow-loud",
            "--json-out",
            str(out),
        ]
    )
    assert code == 0
    payload = json.loads(out.read_text(encoding="utf-8"))
    assert payload["bench"]["name"].startswith("Sonata")
    assert {step["fs"] for step in payload["steps"]} == {176400}


def test_cli_plan_safety_error_is_structured(tmp_path, capsys):
    code = main(["plan", "--profile", "sonata-cosmos", "--sample-rates", "176400"])
    assert code == 2
    payload = json.loads(capsys.readouterr().out)
    assert payload["ok"] is False
    assert "safety limit" in payload["error"]


def test_cli_run_mock_scenario(tmp_path, capsys):
    scenario = {
        "name": "cli-mock",
        "bench": {"name": "Sonata BHD Pro -> E1DA Cosmos ADC (temporary)"},
        "steps": [
            {
                "name": "tone",
                "kind": "thd_vs_level",
                "fs": 176400,
                "level_dbfs": -20.0,
                "frequency": 1000.0,
                "params": {"levels_dbfs": [-20.0], "f0": 1000.0},
            }
        ],
    }
    scenario_path = tmp_path / "scenario.json"
    scenario_path.write_text(json.dumps(scenario), encoding="utf-8")
    store = tmp_path / "store"
    code = main(
        [
            "run",
            "--scenario",
            str(scenario_path),
            "--backend",
            "mock",
            "--store",
            str(store),
            "--duration",
            "0.1",
            "--settle",
            "0.02",
            "--play-tail",
            "0.02",
            "--run-label",
            "cli-run",
        ]
    )
    assert code == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["scenario"] == "cli-mock"
    assert payload["record_ids"] == ["cli-run-tone-000-00"]


def test_cli_run_wasapi_requires_explicit_allow(tmp_path, capsys):
    scenario = {
        "name": "cli-hardware",
        "bench": {"name": "Sonata BHD Pro -> E1DA Cosmos ADC (temporary)"},
        "steps": [
            {
                "name": "tone",
                "kind": "thd_vs_level",
                "fs": 176400,
                "level_dbfs": -60.0,
                "frequency": 1000.0,
                "params": {"levels_dbfs": [-60.0], "f0": 1000.0},
            }
        ],
    }
    path = tmp_path / "scenario.json"
    path.write_text(json.dumps(scenario), encoding="utf-8")
    code = main(
        [
            "run",
            "--scenario",
            str(path),
            "--backend",
            "wasapi",
            "--store",
            str(tmp_path / "store"),
        ]
    )
    assert code == 2
    payload = json.loads(capsys.readouterr().out)
    assert payload["ok"] is False
    assert "allow-hardware" in payload["error"]


def test_cli_run_wdmks_requires_explicit_allow(tmp_path, capsys):
    scenario = {
        "name": "cli-wdmks",
        "bench": {"name": "Sonata BHD Pro -> E1DA Cosmos ADC (temporary)"},
        "steps": [
            {
                "name": "tone",
                "kind": "thd_vs_level",
                "fs": 176400,
                "level_dbfs": -60.0,
                "frequency": 1000.0,
                "params": {"levels_dbfs": [-60.0], "f0": 1000.0},
            }
        ],
    }
    path = tmp_path / "scenario.json"
    path.write_text(json.dumps(scenario), encoding="utf-8")
    code = main(
        [
            "run",
            "--scenario",
            str(path),
            "--backend",
            "wdmks",
            "--store",
            str(tmp_path / "store"),
        ]
    )
    assert code == 2
    payload = json.loads(capsys.readouterr().out)
    assert payload["ok"] is False
    assert "allow-hardware" in payload["error"]


def test_cli_selftest(capsys):
    code = main(["selftest"])
    assert code == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["ok"] is True
