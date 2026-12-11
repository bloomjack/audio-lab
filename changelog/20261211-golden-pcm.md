# 2026-12-11 — Golden PCM и software PCM-codec loopback

- Добавлен `audio_lab.quality.golden`:
  - генерация golden PCM32 для 44.1/48/88.2/96/176.4/192/384;
  - JSON с SHA-256 и expected THD/THD+N/SNR;
  - проверка метрик из сохранённого PCM;
  - exact int16/int24/int32 codec round-trip.
- `scripts/golden_pcm.py` создаёт `measurements/golden/` и
  `measurements/golden-report.json`.
- Все 7 Fs: THD ≈ −99.546, THD+N ≈ −99.534, SNR ≈ 125.000; clipping 0.
- Codec int16/int24/int32: exact.
- Это **software/offline** loopback; физический digital loopback и valid bits
  остаются BLOCKED/DEFERRED.
- Тесты: **154 passed, 1 skipped**.
- Документ: `docs/golden-pcm.md`.
