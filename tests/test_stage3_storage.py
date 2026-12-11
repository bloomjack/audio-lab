import json

import numpy as np
import pytest

from audio_lab.storage.records import (
    MeasurementRecord,
    MeasurementStore,
    read_pcm32,
    write_pcm32,
)


def test_pcm32_round_trip_and_metadata(tmp_path):
    samples = np.linspace(-1.0, 1.0, 1001, dtype=np.float64)
    path = tmp_path / "x.pcm32"
    meta = write_pcm32(path, samples)
    restored = read_pcm32(path)
    assert meta["frames"] == 1001
    assert meta["channels"] == 1
    assert meta["dtype"] == "int32"
    assert abs(restored[0] - samples[0]) < 1e-9
    assert abs(restored[-1] - samples[-1]) < 1e-9


def test_store_saves_pcm_json_and_index(tmp_path):
    store = MeasurementStore(tmp_path / "measurements")
    samples = np.column_stack(
        [
            np.sin(2 * np.pi * 1000 * np.arange(4800) / 48000.0),
            np.zeros(4800),
        ]
    )
    record = MeasurementRecord(
        record_id="run-001",
        kind="thd",
        fs=48000.0,
        channels=2,
        results={"thd_db": -100.0, "harmonics": np.array([-100.0, -110.0])},
        metadata={"bench": "sonata-cosmos"},
    )
    saved = store.save(record, samples)
    assert saved.pcm_file == "run-001.pcm32"
    assert saved.pcm_sha256 is not None
    assert saved.metadata is not None
    assert saved.metadata["pcm"]["clipped_samples"] == 0

    loaded = store.load("run-001")
    assert loaded.kind == "thd"
    assert loaded.results["thd_db"] == -100.0
    assert loaded.results["harmonics"] == [-100.0, -110.0]
    restored = store.read_pcm(loaded)
    assert restored is not None and restored.shape == (4800, 2)

    records = store.list_records(kind="thd")
    assert len(records) == 1
    assert records[0]["record_id"] == "run-001"

    payload = json.loads((tmp_path / "measurements" / "run-001.json").read_text())
    assert payload["pcm_sha256"] == saved.pcm_sha256


def test_store_refuses_duplicate_without_overwrite(tmp_path):
    store = MeasurementStore(tmp_path)
    record = MeasurementRecord(
        record_id="duplicate",
        kind="noise",
        fs=48000.0,
        channels=1,
        results={},
    )
    store.save(record, np.zeros(480))
    with pytest.raises(FileExistsError):
        store.save(record, np.zeros(480))
    store.save(record, np.zeros(480), overwrite=True)


def test_record_rejects_unsafe_id(tmp_path):
    with pytest.raises(ValueError):
        MeasurementRecord(
            record_id="../escape",
            kind="x",
            fs=48000.0,
            channels=1,
            results={},
        )
