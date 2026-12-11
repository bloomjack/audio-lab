# audio-lab — аудиоизмерительный комплекс

Текущий статус:
- **Stage 1** — математическое ядро: реализовано, 90 тестов, принято как основание.
- **Stage 2** — аудио-I/O: mock + WASAPI/WDM-KS. Подтверждены
  **44.1/48/88.2/96/192/384** и **176.4** по THD/THD+N/SNR/АЧХ на WDM-KS;
  текущий стенд — **176.4/32**: 1 кГц −1 dBFS THD+N −105.43, SNR 111.95;
  АЧХ ripple 0.035, 40 кГц −0.08 дБ, 80 кГц −2.28 дБ; crosstalk −143.0.
  IMD 88.2/176.4 стабильно хуже (−78 CCIF / −58 SMPTE), чем 96/192/384, и
  пока не принят. WASAPI непригоден; WDM-KS endpoint держат Multitone и
  Tweak Cosmos — закрывать оба. Абсолютная калибровка NOT_APPLICABLE;
  drift ~1 ppm; latency BLOCKED; valid bits BLOCKED/DEFERRED; AES17-like.
  См. `docs/176k-validation.md`.
- **Stage 3A** — измерительное ядро для ЦАП: SFDR, IMD, crosstalk, шум,
  A-weighting, АЧХ/фильтры, калибровка, PCM/JSON/SQLite, профили Sonata/AK4499EX,
  декларативные сценарии и CLI. См. `docs/stage3a-report.md`.
- **Stage 3B** — аппаратный runner: сценарий → сигнал → loopback → анализ →
  `MeasurementStore`; mock проверен end-to-end, WASAPI/WDM-KS только с
  `--allow-hardware`. См. `docs/stage3b-report.md`.
- **Stage 3D (P0, в работе)** — Level/DC, H2–H20, DNR/linearity/ENOB,
  multitone, bandwidth; runner kinds `level/dnr/multitone/bandwidth`.
  Гармонические alias-флаги, crest-optimization, CLI-подкоманды и P1 ещё нет.
  См. `docs/stage3d-report.md`. GUI/MCP — позже.

## Установка и тесты

```powershell
pip install -e ".[test]"
python -m pytest -q
python -m pytest --cov=audio_lab --cov-report=term-missing -q
python scripts/stage1_metrics.py
python scripts/probe_audio_formats.py
python -m audio_lab.cli selftest
python -m audio_lab.cli plan --profile ak4499ex --allow-loud --json-out plan.json
python -m audio_lab.cli run --scenario plan.json --backend mock --store measurements --allow-loud
python -m audio_lab.cli run --scenario plan.json --backend wdmks --allow-hardware --store measurements
```

Фактически: **154 passed, 1 skipped** (hardware marker); общее покрытие 78%,
`wasapi.py` 10% (потоковые ветки требуют железа/оператора). Stage 1-ядро — 85%.

## Что уже есть

- Математическое ядро: генерация sine/multitone/noise, TPDF/квантование,
  BH7/rFFT/PSD/полосы/RMS, sine/harmonic fit, THD/THD+N/SNR/SINAD, dBFS/dBc.
- Audio I/O: типизированные `DeviceInfo/PcmFormat/PcmBlock/StreamStats`,
  PCM int16/int24/int32, L/R/SUM/AVERAGE, clipping, `ClockDriftEstimator`,
  mock backend, WASAPI/PortAudio backend.
- WASAPI exclusive с `explicit_sample_format=True`; 32-битный контейнер
  не считается 32 значащими битами.
- Stage 3A: SFDR/спуры, CCIF/SMPTE/DIN IMD, crosstalk, шум/A-weighting,
  сводка АЧХ, вольтовая калибровка, int32 PCM + JSON + SQLite, профили
  Sonata/AK4499EX, сценарии и CLI `analyze`/`plan`/`selftest`.
- Stage 3B: runner сценариев, mock loopback, запись каждого захвата,
  `audio-lab run` для mock/WASAPI/WDM-KS; 44.1 и 48 WDM-KS проверены.

## Документы

- `docs/ADR-001-stack.md` — стек DSP и проверка кандидатов.
- `docs/ADR-002-audio-io.md` — sounddevice/PortAudio, WASAPI, лицензии, формат.
- `docs/units-and-formulas.md` — единицы, формулы, reference, допуски.
- `docs/numerical-limits.md` — численные ограничения Stage 1.
- `docs/architecture.md` — слои, контракты, план этапов.
- `docs/stage1-report.md` — отчёт Stage 1.
- `docs/stage2-plan.md` — план Stage 2 и чек-лист оператора.
- `docs/stage2-report.md` — текущий отчёт Stage 2 и блокеры.
- `docs/stage3a-plan.md` — план измерительного ядра для ЦАП.
- `docs/stage3a-report.md` — отчёт Stage 3A, ограничения и следующий шаг.
- `docs/stage3b-plan.md` — план аппаратного runner.
- `docs/stage3b-report.md` — отчёт Stage 3B и ограничения.
- `docs/stage3d-report.md` — Stage 3D P0: level/H2–H20/DNR/multitone/bandwidth.
- `docs/rew-verification.md` — REW MCP-коннектор и RTA-проверка 176.4.
- `docs/golden-pcm.md` — golden PCM и программный PCM-codec loopback.
- `docs/44k1-validation.md` — 44.1/32: WASAPI vs WDM-KS, refine-f0/notch.
- `docs/48k-validation.md` — 48/32: подтверждение, АЧХ, crosstalk.
- `docs/96k-validation.md` — 96/32: подтверждение, АЧХ до 40 кГц.
- `docs/192k-validation.md` — 192/32: подтверждение, АЧХ до 80 кГц.
- `docs/384k-validation.md` — 384/32: подтверждение, АЧХ до 160 кГц.
- `docs/384k-timing.md` — drift ~1 ppm, latency BLOCKED, low-bit проверка.
- `docs/88k-validation.md` — 88.2/32: THD/SNR/АЧХ подтверждены; IMD не принят.
- `docs/176k-validation.md` — 176.4/32: THD/SNR/АЧХ подтверждены; IMD не принят.
- `docs/verifier-brief.md` — краткая справка для верификатора.
- `docs/agent-git-playbook.md` — памятка ИИ-агентам по созданию, публикации и проверке Git-репозиториев.
- `docs/stage3c-inventory.md` — матрица Stage 3C.
- `docs/stage3c-report.md` — отчёт Stage 3C (baseline/THD+N/блокеры).
- `docs/stage3c-calibration-plan.md` — план калибровки V/count/bit-perfect.
- `docs/stage3c-aes17-options.md` — варианты AES17.
- `docs/stage3c-88200-176400-plan.md` — план 88.2/176.4.

## Структура

- `src/audio_lab/units.py`, `dsp/`, `signals/`, `measurements/` — Stage 1/3A.
- `src/audio_lab/audio_io/` — Stage 2 контракты, PCM, mock, WASAPI, WDM-KS, drift.
- `src/audio_lab/calibration/`, `storage/`, `experiments/` — Stage 3A/3B.
- `src/audio_lab/experiments/runner.py` — mock/WASAPI/WDM-KS loopback runner.
- `src/audio_lab/cli.py` — `analyze`/`plan`/`run`/`selftest`; `run --backend
  wasapi|wdmks` требует `--allow-hardware`.
- `tests/` — 154 автотеста (+1 hardware-gated).
- `scripts/` — метрики Stage 1, read-only WASAPI probe и
  `rate_path_isolation.py` для изоляции ФНЧ по Fs.

## Репозиторий и данные

- GitHub: https://github.com/bloomjack/audio-lab (public).
- В Git входят исходники, тесты, docs, scripts, changelog и малые JSON/эталонные PCM.
- Не входят: measurements/store/ (сырые захваты), Tweak_Cosmos/, MultitoneSetup/, PDF/MHTML/ZIP-справочники — см. .gitignore.
- Большие данные хранить отдельно; при необходимости подключить Git LFS.
