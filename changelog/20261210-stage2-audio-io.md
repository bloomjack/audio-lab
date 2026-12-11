# 2026-12-10 — Stage 2: аудио-I/O (mock + WASAPI read-only)

- Добавлен `audio_lab.audio_io`: типы, PCM int16/int24/int32, L/R/SUM/AVERAGE,
  clipping, mock backend, clock drift estimator, WASAPI/PortAudio backend.
- `sounddevice==0.5.6` (MIT) + PortAudio; WASAPI exclusive с
  `explicit_sample_format=True`; int32 container не считается 32 valid bits.
- Read-only probe: Sonata output (WASAPI 12) и Cosmos ADC input (WASAPI 13)
  поддерживают 44.1…384 кГц × int16/int24/int32 exclusive.
- Тесты: 104 passed, 1 skipped (hardware marker); общее покрытие 74%,
  wasapi.py 12% (потоковые ветки не запускались).
- Реальные exclusive-потоки **BLOCKED** до подтверждения оператора (распайка,
  диапазон 4.5 В, DIP/mono, безопасный уровень).
- Документы: `docs/ADR-002-audio-io.md`, `docs/stage2-plan.md`,
  `docs/stage2-report.md`; обновлены README/architecture.

## Реальный loopback (позже в тот же день)

- 48/96/192/384 кГц, int32: чистый 1 кГц, transfer −7.31 дБ, under/over/clip 0.
- 44.1/88.2/176.4: боковые полосы/residual; не приняты, нужна настройка клока.
- int24 ненадёжен на 96/44.1; эталонный формат int32, valid bits не подтверждены.
- PortAudio отвергает RawOutputStream из вторичного потока; loopback открывает оба потока в главном.
