# 2026-12-10 — Stage 3A: измерительное ядро для ЦАП

- Добавлены `dsp.weighting` (A-weighting), `measurements.spurs` (SFDR/спуры),
  `measurements.imd` (CCIF/SMPTE/DIN), `measurements.crosstalk`,
  `measurements.noise`, `measurements.filters`.
- Добавлена `calibration.voltage` с явным анкором полной шкалы в V RMS;
  никакого автоматического толкования «4.5 В» как RMS/peak.
- Добавлен `storage.records`: int32 PCM + JSON + SQLite, SHA-256, повторное
  чтение PCM.
- Добавлены `experiments.profiles` (Sonata, AK4499EX, стенд) и
  `experiments.scenario` (декларативные шаги, Nyquist/safety-валидация).
- Добавлен CLI `audio-lab` / `python -m audio_lab.cli`:
  `analyze`, `plan`, `selftest`.
- 44.1-семейство Sonata зафиксировано как `source_limited`: у Cosmos нет
  пользовательских DPLL/clock-настроек; это не блокирует ПО.
- Тесты: **127 passed, 1 skipped**; общее покрытие 76%; новые модули 80–98%.
- Документы: `docs/stage3a-plan.md`, `docs/stage3a-report.md`; обновлены
  README, architecture, units-and-formulas, Stage 2 report/plan.
- Следующий шаг: аппаратный runner сценариев, абсолютная калибровка, затем GUI
  реального времени.
