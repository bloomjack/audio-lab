# 2026-12-11 — Stage 3C: baseline, THD+N audit, offline tests

- Baseline: 141 passed до изменений; 145 passed, 1 skipped после.
- Инвентаризация: `docs/stage3c-inventory.md`.
- Отчёт: `docs/stage3c-report.md`.
- План калибровки: `docs/stage3c-calibration-plan.md`.
- THD+N аудит на сохранённом PCM 384/32:
  - −20 dBFS: THD+N −98.07, THD+SNR −98.38, Δ +0.31 dB;
  - −1 dBFS: THD+N −105.90, THD+SNR −105.89, Δ −0.01 dB.
  Причина Δ: notch THD+N включает шум внутри H2–H4 exclusion bands и H5+;
  THD+SNR их не включает. Файл: `measurements/stage3c-thdn-audit.json`.
- Добавлены offline-тесты: non-finite, zero, odd N, THD+N≠THD+SNR.
- `fit_sine`/`fit_harmonics` теперь отклоняют NaN/Inf.
- AES17 переименован в AES17-like в документации; сертификация не заявлена.
- V/count, bit-perfect, valid bits, latency — BLOCKED/UNVERIFIED.
- Stage 3D+ не начаты.
