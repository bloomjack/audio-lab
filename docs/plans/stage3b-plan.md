# Stage 3B — аппаратный runner сценариев

**Статус:** реализовано 2026-12-11 на mock; реальный WASAPI-прогон требует
операторского подтверждения.

## 1. Цель

Связать декларативный `DacScenario` с `audio_io`:

1. сгенерировать сигнал для каждого шага;
2. проиграть его через DAC и захватить через ADC;
3. проанализировать захват тем же измерительным ядром Stage 3A;
4. сохранить PCM, параметры и результаты в `MeasurementStore`.

## 2. Файлы

```text
src/audio_lab/experiments/runner.py
src/audio_lab/audio_io/mock.py      # mock loopback
src/audio_lab/audio_io/wdmks.py     # 44.1 diagnostic host path
src/audio_lab/cli.py                # команда run
tests/test_stage3_runner.py
tests/test_stage3_cli.py
docs/plans/stage3b-plan.md
docs/reports/stage3b-report.md
```

## 3. Порядок работы

1. `RunnerConfig`: устройства, dtype, duration, settle, tail, safety.
2. `DacMeasurementRunner`: шаги level/frequency/noise/SFDR/IMD/crosstalk/
   frequency response.
3. `MockBackend.loopback` — bit-exact проверка без железа.
4. `audio-lab run` — mock или WASAPI; WASAPI только с `--allow-hardware`.
5. Каждый захват — отдельный `MeasurementRecord`; summary АЧХ — отдельная запись.

## 4. Критерии приёмки

- [x] mock-сценарий выполняется end-to-end;
- [x] каждый шаг сохраняет PCM + JSON + SQLite;
- [x] результаты читаются обратно из `MeasurementStore`;
- [x] safety-limit и Nyquist проверяются до генерации;
- [x] WASAPI/WDM-KS нельзя открыть без `--allow-hardware`;
- [x] полный pytest проходит;
- [x] реальный WDM-KS 44.1 smoke/validation выполнен;
- [ ] реальный WASAPI 44.1 — не принят (нетранспарентный путь);
- [x] 44.1/32 и 48/32 подтверждены на WDM-KS (refine-f0 + AES17-like notch).

## 5. Безопасность

- Уровень по умолчанию ограничен `BenchProfile.safety_max_dbfs` (−20 dBFS).
- `--allow-loud` требуется для более высоких уровней.
- Первый реальный прогон — короткий, на низком уровне, с проверкой clipping и
  under/overrun.
- Runner не меняет DIP, диапазон ADC, clock/DPLL и не включает питание DUT.
