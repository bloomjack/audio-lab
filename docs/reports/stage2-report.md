# Отчёт Stage 2 — аудиоинтерфейс

**Дата:** 2026-12-10, обновлено 2026-12-11. **Статус:** программный слой и
реальный loopback выполнены; метрология — WDM-KS.

## 1. Реализовано

- `audio_io.types/pcm/clocks/mock`: типы, PCM int16/int24/int32,
  L/R/SUM/AVERAGE, clipping, mock backend, drift estimator.
- `audio_io.wasapi`: WASAPI exclusive
  (`exclusive=True, auto_convert=False, explicit_sample_format=True`),
  `capture`, `play`, `loopback`, read-only `probe_formats`.
- `audio_io.wdmks`: WDM-KS backend.
- `scripts/probe_audio_formats.py` — read-only опрос форматов.
- `scripts/hardware_loopback.py` — безопасный loopback с уровнем по умолчанию
  −60 dBFS и запретом >−20 dBFS без `--allow-loud`.
- Тесты: **154 passed, 1 skipped** (hardware marker), покрытие ~78%;
  `wasapi.py` 10% — потоковые ветки проверяются с железом.

## 2. Реальный loopback

Sonata BHD Pro → E1DA Cosmos ADC; int32. Оба потока открываются в главном
потоке: PortAudio на этом хосте отвергает `RawOutputStream` во вторичном
Python-потоке (`Invalid device`).

Ключевые ограничения:

- стартовый fade/DC-переходник ~0.3 с — первые 0.3 с не анализировать;
- int24 ненадёжен на части Fs; эталонный формат — int32;
- 32-битный контейнер не означает 32 valid bits (`valid_bits=None`);
- WDM-KS endpoint иногда требует повторного `query_devices`/переоткрытия;
- Multitone Analyzer и Tweak Cosmos держат endpoint — закрывать перед
  прогоном.

## 3. Результаты

Все частоты **44.1 / 48 / 88.2 / 96 / 176.4 / 192 / 384** подтверждены на
WDM-KS по THD/THD+N/SNR/АЧХ. Детали:

- `docs/validation/44k1-validation.md`
- `docs/validation/48k-validation.md`
- `docs/validation/88k-validation.md`
- `docs/validation/96k-validation.md`
- `docs/validation/176k-validation.md`
- `docs/validation/192k-validation.md`
- `docs/validation/384k-validation.md`

WASAPI 44.1 и НЧ-48/384 не приняты. Причины — `docs/decisions/ADR-002-audio-io.md`.

## 4. Ограничения

1. WASAPI-путь нетранспарентен для 44.1/НЧ-48/384; использовать WDM-KS.
2. int24 не является безопасным форматом на всех Fs; int32 — рабочий.
3. valid bits int32 не подтверждены; 32-битный контейнер не равен 32 valid.
4. Drift ~1.1 ppm; round-trip latency — BLOCKED.
5. Абсолютная калибровка в вольтах — NOT_APPLICABLE для текущего стенда.

## 5. Критерии Stage 2

- [x] mock backend и контракты покрыты тестами;
- [x] read-only форматы и устройства проверены;
- [x] реальный capture/playback на 44.1/48/88.2/96/176.4/192/384, int32;
- [x] underrun/overrun/clipping = 0 в принятых прогонах;
- [x] маршрутизация L/R и crosstalk проверены;
- [x] drift измерен;
- [ ] valid bits int32 — не подтверждены;
- [ ] round-trip latency — BLOCKED.

## 6. Следующий шаг

Stage 2 остаётся частично принятым. Stage 3A/3B реализованы отдельно.
Для закрытия Stage 2 нужны протокол round-trip latency и подтверждение
valid bits; WASAPI-путь остаётся отдельным дефектом.
