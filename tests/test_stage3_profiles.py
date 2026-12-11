from dataclasses import replace

import pytest

from audio_lab.experiments.profiles import AK4499EX_BENCH, COSMOS_ADC_4V5, PROFILES
from audio_lab.experiments.scenario import DacScenario, ScenarioStep, build_dac_scenario


def test_sonata_scenario_is_locked_to_48k():
    scenario = build_dac_scenario(COSMOS_ADC_4V5)
    scenario.validate(allow_loud=True)
    rates = {step.fs for step in scenario.steps}
    assert rates == {176400}
    assert "crosstalk" in {step.kind for step in scenario.steps}


def test_ak4499ex_scenario_includes_44_family_and_all_kinds():
    scenario = build_dac_scenario(AK4499EX_BENCH)
    scenario.validate(allow_loud=True)
    rates = {step.fs for step in scenario.steps}
    assert {44100, 48000, 96000, 192000, 384000}.issubset(rates)
    kinds = {step.kind for step in scenario.steps}
    assert {
        "thd_vs_level",
        "thd_vs_freq",
        "noise",
        "sfdr",
        "imd_ccif",
        "imd_smpte",
        "crosstalk",
        "frequency_response",
    } == kinds
    payload = scenario.as_dict()
    assert payload["bench"]["dac"]["name"] == "AK4499EX"
    assert len(payload["steps"]) == len(scenario.steps)


def test_scenario_safety_limit_is_enforced():
    scenario = build_dac_scenario(COSMOS_ADC_4V5)
    with pytest.raises(ValueError):
        scenario.validate()


def test_locked_bench_rejects_other_sample_rates():
    scenario = build_dac_scenario(COSMOS_ADC_4V5, sample_rates=(48000,))
    with pytest.raises(ValueError, match="locked"):
        scenario.validate(allow_loud=True)


def test_parallel_bench_rejects_crosstalk_step():
    scenario = DacScenario(
        name="parallel-crosstalk",
        bench=replace(COSMOS_ADC_4V5, stereo=False),
        steps=(
            ScenarioStep(
                name="xtalk",
                kind="crosstalk",
                fs=176400,
                level_dbfs=-20.0,
                frequency=1000.0,
                params={"f0": 1000.0},
            ),
        ),
    )
    with pytest.raises(ValueError, match="parallel"):
        scenario.validate()


def test_profile_lookup_and_invalid_fs():
    assert PROFILES["sonata-cosmos"] is COSMOS_ADC_4V5
    assert PROFILES["ak4499ex"] is AK4499EX_BENCH
    assert COSMOS_ADC_4V5.channel_swap is False
    with pytest.raises(ValueError):
        COSMOS_ADC_4V5.dac.validate_fs(768000)
