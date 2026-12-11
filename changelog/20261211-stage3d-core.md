# 2026-12-11 — Stage 3D P0: первый инкремент

- Добавлены `measure_level` (RMS/peak/p-p/crest/DC/clipping/optional V RMS).
- Добавлены `measure_dnr`, `measure_linearity`, `estimate_enob`.
- Добавлен `measure_multitone` (joint LSQ, residual, crest, collisions,
  clock-ratio refine).
- Добавлены `measure_band_power`, `measure_cumulative_bands`, A-weighting.
- H2–H20 доступны через `n_harmonics=20`.
- Runner kinds: `level`, `dnr`, `multitone`, `bandwidth`.
- Аппаратный smoke 176.4/32: level RMS −21.21 dBFS, DNR 119.47 dB,
  multitone residual −84.55 dBFS, bandwidth работает.
- Тесты: **151 passed, 1 skipped**.
- Не закрыто: alias/out-of-band flags, crest optimization, product masks,
  CLI analyze для новых модулей, P1 jitter/time response.
- Документ: `docs/stage3d-report.md`.
