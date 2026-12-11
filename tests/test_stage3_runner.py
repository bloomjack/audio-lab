from dataclasses import replace

import numpy as np

from audio_lab.audio_io.mock import MockBackend
from audio_lab.experiments.profiles import COSMOS_ADC_4V5
from audio_lab.experiments.runner import DacMeasurementRunner, RunnerConfig
from audio_lab.experiments.scenario import DacScenario, ScenarioStep
from audio_lab.signals.generate import sine
from audio_lab.storage.records import MeasurementStore


def _scenario() -> DacScenario:
    steps = (
        ScenarioStep(
            name="levels",
            kind="thd_vs_level",
            fs=176400,
            level_dbfs=-20.0,
            frequency=1000.0,
            params={"levels_dbfs": [-20.0, -60.0], "f0": 1000.0},
        ),
        ScenarioStep(name="noise", kind="noise", fs=176400, params={"band": [20.0, 20000.0]}),
        ScenarioStep(
            name="sfdr",
            kind="sfdr",
            fs=176400,
            level_dbfs=-20.0,
            frequency=1000.0,
            params={"f0": 1000.0, "n_harmonics": 4},
        ),
        ScenarioStep(
            name="imd",
            kind="imd_ccif",
            fs=176400,
            level_dbfs=-20.0,
            params={"f1": 19000.0, "f2": 20000.0},
        ),
        ScenarioStep(
            name="xtalk",
            kind="crosstalk",
            fs=176400,
            level_dbfs=-20.0,
            frequency=1000.0,
            params={"f0": 1000.0, "driven_channel": 0},
        ),
        ScenarioStep(
            name="response",
            kind="frequency_response",
            fs=176400,
            level_dbfs=-20.0,
            params={"frequencies": [20.0, 1000.0, 20000.0]},
        ),
    )
    return DacScenario(
        name="mock-stage3b",
        bench=replace(COSMOS_ADC_4V5, stereo=True, channel_swap=False),
        steps=steps,
    )


def test_runner_executes_mock_scenario_and_stores_every_capture(tmp_path):
    store = MeasurementStore(tmp_path / "store")
    runner = DacMeasurementRunner(
        MockBackend(),
        store,
        RunnerConfig(
            output_device=1,
            input_device=0,
            duration_s=0.2,
            settle_s=0.05,
            play_tail_s=0.05,
            run_label="mock-run",
        ),
    )
    scenario = _scenario()
    result = runner.run(scenario)
    assert result.scenario == "mock-stage3b"
    assert len(result.record_ids) == 10
    records = store.list_records()
    assert len(records) == 10

    level_record = store.load("mock-run-levels-000-00")
    assert level_record.kind == "thd_vs_level"
    assert abs(level_record.results["harmonics"]["fundamental_dbfs_peak"] + 20.0) < 0.1
    assert level_record.pcm_file is not None

    noise_record = store.load("mock-run-noise-001-00")
    assert noise_record.kind == "noise"
    assert noise_record.results["noise"]["rms"] == 0.0

    xtalk_record = store.load("mock-run-xtalk-004-00")
    assert xtalk_record.results["crosstalk"]["crosstalk_db"] == float("-inf")

    summary_record = store.load("mock-run-response-005-summary")
    assert summary_record.kind == "frequency_response_summary"
    assert abs(summary_record.results["summary"]["passband_ripple_db"]) < 0.01


def test_runner_stage3d_level_dnr_multitone_bandwidth(tmp_path):
    store = MeasurementStore(tmp_path / "store")
    scenario = DacScenario(
        name="stage3d-core",
        bench=replace(COSMOS_ADC_4V5, channel_swap=False),
        steps=(
            ScenarioStep(name="lvl", kind="level", fs=176400, level_dbfs=-20.0, frequency=1000.0),
            ScenarioStep(name="dnr", kind="dnr", fs=176400, level_dbfs=-60.0, frequency=1000.0,
                         params={"band": [20.0, 20000.0]}),
            ScenarioStep(name="mt", kind="multitone", fs=176400, level_dbfs=-20.0,
                         params={"frequencies": [1000.0, 2000.0, 5000.0]}),
            ScenarioStep(name="bw", kind="bandwidth", fs=176400,
                         params={"edges": [20.0, 1000.0, 20000.0]}),
        ),
    )
    runner = DacMeasurementRunner(
        MockBackend(),
        store,
        RunnerConfig(output_device=1, input_device=0, duration_s=0.2, settle_s=0.05,
                     play_tail_s=0.05, run_label="stage3d"),
    )
    result = runner.run(scenario)
    assert len(result.record_ids) == 4
    assert store.load("stage3d-lvl-000-00").results["level"]["rms"] > 0.0
    assert "dnr" in store.load("stage3d-dnr-001-00").results
    assert len(store.load("stage3d-mt-002-00").results["multitone"]["amplitudes"]) == 3
    assert len(store.load("stage3d-bw-003-00").results["bands"]) == 2


def test_runner_refines_clock_offset_frequency():
    x = sine(65536, 176400.0, 1000.2, 0.5)
    f0 = DacMeasurementRunner._refine_f0(x, 176400.0, 1000.0)
    assert abs(f0 - 1000.2) < 0.05


def test_runner_rejects_bad_generation_level(tmp_path):
    store = MeasurementStore(tmp_path / "store")
    scenario = DacScenario(
        name="too-loud",
        bench=COSMOS_ADC_4V5,
        steps=(
            ScenarioStep(
                name="loud",
                kind="thd_vs_level",
                fs=176400,
                level_dbfs=-1.0,
                frequency=1000.0,
                params={"levels_dbfs": [-1.0]},
            ),
        ),
    )
    runner = DacMeasurementRunner(
        MockBackend(),
        store,
        RunnerConfig(output_device=1, input_device=0, allow_loud=False),
    )
    try:
        runner.run(scenario)
    except ValueError as exc:
        assert "safety limit" in str(exc)
    else:
        raise AssertionError("runner should reject a loud scenario")
