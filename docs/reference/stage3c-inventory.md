# Stage 3C — инвентаризация и baseline

**Дата:** 2026-12-11. **База:** Stage 3B. **Статус:** 3C начат; 3D+ не начаты.

## 1. Baseline

- Python 3.12.10; NumPy 2.5.5; SciPy 1.18.1; sounddevice 0.5.6;
  pytest 9.2.0; pytest-cov 7.1.0.
- `pytest`: **145 passed, 1 skipped** (hardware marker).
- `selftest`: THD/THD+N/SNR в допусках (Stage 1 reference).
- VCS: каталог не является git-репозиторием; commit hash отсутствует.
  Контроль фиксируется PCM SHA-256 и отчётами.
- Контрольные PCM: `384k-long32-...-01` (-20 dBFS, SHA
  `134dbf...0199`) и `...-02` (-1 dBFS, SHA `a1ef...78a6`).

## 2. Матрица требований

| Требование | Реализация | Тест / доказательство | Статус |
|---|---|---|---|
| PCM + hash + metadata | `storage.records.MeasurementStore`, int32 + JSON + SQLite | `test_stage3_storage.py`; `measurements/store/` | CONFIRMED |
| Произвольные каналы/Fs в DSP | `audio_io.types`, массивы `(frames, channels)` | `test_audio_*`, FFT/PSD параметризация | PARTIAL (стенд 2ch) |
| Единицы dBFS/dBc/V/PSD | `units.py`; явные dBFS peak/RMS, PSD | `test_units.py`, docs | CONFIRMED |
| Provenance | metadata Fs/format/backend/step/stats | `runner.py`, JSON records | PARTIAL (нет полного firmware/device ID) |
| PASS/FAIL/BLOCKED | частично: `source_limited`, safety errors | `scenarios`, runner | PARTIAL (нет полного enum в отчётах) |
| Safety | `safety_max_dbfs`, `--allow-loud`, `--allow-hardware`, Tweak note | tests + docs | PARTIAL (нет graceful mute/stop API) |
| Dependency/license audit | версии зафиксированы; NumPy/SciPy/sounddevice | `pyproject.toml`, pip show | CONFIRMED |
| Voltage calibration | `VoltageCalibration` API только | unit tests | NOT_APPLICABLE (эталона не будет) |
| PCM16/24/32 packing | `pcm.py` | `test_audio_pcm.py` | CONFIRMED (packing) |
| Bit-perfect / valid bits | software codec/golden PCM; physical digital loopback отложен | `tests/test_golden_pcm.py`, `measurements/golden-report.json` | PARTIAL: software PASS, physical BLOCKED |
| Repeatability 44.1/48/96/192/384 | WDM-KS прогоны | `docs/*-validation.md` | CONFIRMED |
| 88.2/176.4 | запланированы | hardware switch required | PLANNED |
| Drift | `estimate_tone_drift` | `docs/validation/384k-timing.md` | CONFIRMED relative (~1 ppm) |
| Round-trip latency | `estimate_latency` | нет синхромаркера/меток | BLOCKED |
| FFT coherent gain/ENBW | `windows.py` | `test_windows.py` | CONFIRMED |
| PSD Parseval/one-sided | `psd.py` | `test_psd.py` | CONFIRMED (rect/BH7) |
| THD/SNR/THD+N definitions | `harmonics.py` | `test_measurements.py`, Stage3C audit | CONFIRMED with caveat |
| Power balance | `stage3c_thdn_audit.py` | `measurements/stage3c-thdn-audit.json` | CONFIRMED explanation |
| AES17 | `method="notch"` | not certified | AES17-LIKE |
| A-weighting | analytic IEC curve | `test_stage3_measurements.py` | PARTIAL (standard revision not pinned) |
| Deterministic fixtures | reference/noise/sine fixtures | tests | PARTIAL (NaN/zero/odd added; more needed) |
| GUI/MCP | нет | — | NOT STARTED |

## 3. Контрольные значения 384/32

- 1 кГц, −1 dBFS: THD −106.42, THD+N −105.90, SNR 115.26 dB.
- 1 кГц, −20 dBFS: THD −124.82, THD+N −98.07, SNR 98.39 dB.
- Шум 20 Гц–20 кГц: −121.44 dBFS; A-weighting −123.59.
- АЧХ ripple 0.050 dB; crosstalk −138.12 dB; IMD CCIF −120.66,
  SMPTE −96.21.
- 160 кГц: −17.8 dB; это ограничение тракта, не полная полоса.

## 4. Открытые P0

1. V/count: NOT_APPLICABLE — эталона не будет.
2. Physical digital loopback/valid bits — BLOCKED/DEFERRED; software codec и golden PCM PASS.
3. Latency — BLOCKED: нет синхромаркера/меток callback.
4. AES17 методика и ревизия стандарта; сейчас только AES17-like.
5. Полный status enum и provenance в отчётах.
6. 88.2/176.4 — запланировать после переключения аппарата.
