# 2026-12-10 — Stage 1: математическое ядро

- Создан пакет `audio_lab` (Python 3.12, NumPy 2.5.5, SciPy 1.18.1).
- Реализованы signals (sine/multitone/noise/TPDF/quantize/reference),
  dsp (BH7 windows, rFFT, PSD, power, sine/harmonic fit), measurements
  (THD/THD+N/SNR/SINAD), units.
- Добавлены 90 автотестов; `pytest` — 90 passed, покрытие 85%.
- Проверены кандидаты pyfar/Phonalyser/phonometry/Chirplab/MeasureLab;
  ADR: `docs/ADR-001-stack.md`.
- Reference: THD −99.5468 дБ, THD+N −99.5344 дБ, SNR 125 дБ;
  максимальные ошибки уровней/FFT/PSD — на уровне float64.
- Stage 2 (аппаратура/WASAPI) не начат: ожидает подтверждения Stage 1.
- Отчёт: `docs/stage1-report.md`; численные ограничения:
  `docs/numerical-limits.md`.
