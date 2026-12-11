# 2026-12-11 — Stage 3B: аппаратный runner сценариев

- Добавлен `experiments.runner`: `DacMeasurementRunner`, `RunnerConfig`,
  `RunResult`; генерация сигналов, loopback, анализ Stage 3A и запись в
  `MeasurementStore`.
- `MockBackend.loopback` — bit-exact play→capture.
- CLI `audio-lab run`: mock и wasapi; WASAPI только с `--allow-hardware`;
  поддержка JSON-сценария из `audio-lab plan`.
- Mock end-to-end 48 кГц: 20 записей (PCM + JSON + SQLite), summary АЧХ.
- Тесты: **131 passed, 1 skipped**; покрытие 78%, runner 87%.
- Реальный WASAPI-прогон runner не выполнялся — нужен операторский smoke-тест.
- Документы: `docs/stage3b-plan.md`, `docs/stage3b-report.md`.
