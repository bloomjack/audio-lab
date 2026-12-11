# Stage 2 — план аппаратного интерфейса

**Статус:** реализация mock/WASAPI-слоя начата; реальные потоки **BLOCKED** до
подтверждения оператора. Вход в этап: Stage 1 принят.

## 1. Цель

Реализовать независимый от DSP слой аудио-IO для Windows 11:
WASAPI exclusive, перечисление устройств/форматов, сырые PCM, контроль
underrun/overrun/clipping/latency/clock drift, L/R/L+R. Без скрытого SRC и без
предположения, что 32-битный контейнер = 32 значащих бита.

## 2. Файлы

```
src/audio_lab/audio_io/
  types.py      # DeviceInfo, PcmFormat, PcmBlock, StreamStats, CaptureResult
  pcm.py        # int16/int24/int32 packing, channel routing, clipping
  clocks.py     # DriftEstimate, ClockDriftEstimator
  mock.py       # детерминированный mock backend
  wasapi.py     # SoundDeviceBackend (PortAudio/WASAPI exclusive)
tests/
  test_audio_pcm.py
  test_audio_mock.py
  test_audio_wasapi.py   # hardware marker, по умолчанию skip
scripts/
  probe_audio_formats.py # read-only capability probe
docs/
  ADR-002-audio-io.md
  stage2-plan.md
  stage2-report.md
```

Зависимости: `sounddevice==0.5.6` (MIT) + PortAudio (MIT); уже зафиксированы.

## 3. Этапы работ

1. ADR и безопасная инвентаризация WASAPI/форматов.
2. Типы и PCM-упаковка; тесты round-trip/каналов/clipping.
3. Mock backend: capture/playback/loopback, underrun/overrun, latency.
4. ClockDriftEstimator; тесты ppm.
5. WASAPI backend: `WasapiSettings(exclusive=True, auto_convert=False,
   explicit_sample_format=True)`, raw streams, статусы.
6. Hardware probe (read-only) и отчёт.
7. Аппаратный loopback/захват — 44.1/32, 48/32, 96/32, 192/32 и 384/32 подтверждены на WDM-KS
   после refine-f0 + AES17-like notch. На момент плана стенд был hard-locked 384.
   WASAPI 44.1 и НЧ WASAPI 48 — отдельный дефект пути.
8. Отчёт Stage 2 и запрос перехода.

## 4. Критерии приёмки (AGENTS.md §5)

- [x] mock backend проходит тесты;
- [x] перечисление устройств и форматов read-only проверено;
- [x] реальный захват и воспроизведение на 44.1/48/96/192/384 (int32) на WDM-KS;
- [x] 44.1/32, 48/32, 96/32, 192/32 и 384/32 приняты на WDM-KS (THD/THD+N/SNR/AЧХ/crosstalk);
- [x] 88.2/176.4 проверены (см. `docs/validation/`); 768 не проверялся;
- [x] маршрутизация/масштаб 48-family: transfer −7.31 дБ — исторический результат;
- [x] непроверенные режимы явно перечислены (см. report).
- [ ] аппаратная проверка частичная: latency/drift и valid bits ещё открыты.

## 5. Безопасность и оператор

Перед реальными потоками оператор подтверждает:

1. Sonata BHD Pro 4.4 мм → два отдельных XLR Cosmos ADC (L/R), без соединения
   активных балансных выходов с землёй/между каналами.
2. Диапазон Cosmos ADC — **4.5 В** по установленным перемычкам (проверить
   вручную).
3. DIP/mono-stereo режим и маршрутизация подтверждены; программный L+R не
   считается аппаратным mono.
4. Первый прогон — на низком уровне; повышать только после проверки запаса до
   clipping.
5. Устройства/индексы: Sonata WASAPI output 12, Cosmos WASAPI input 13
   (проверить после переподключения).
6. Разрешение на открытие real exclusive streams.

## 6. Что не входит

- Ресемплинг, микширование, float32-конверсия.
- Калибровка в вольтах и A-weighting (Stage 3).
- GUI/MCP.
- Аппаратные измерения при отсутствии подтверждения.
