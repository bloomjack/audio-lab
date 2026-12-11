# Архитектура и план

## 1. Принципы

- DSP-ядро не зависит от GUI, аудиоустройств, MCP и ОС-специфичных API.
- Все вычисления — float64; входы валидируются; ошибки структурированы
  (`ValueError` для параметров, будущие доменные исключения — в Stage 2+).
- Сторонние реализации используются по назначению: SciPy для FFT/PSD/оптимизации,
  NumPy для массивов/LSQ. Собственные формулы — только предметные соглашения,
  документированные и покрытые независимыми тестами.
- Каждый этап заканчивается отчётом, тестами и запросом подтверждения; переход
  к следующему этапу без подтверждения запрещён.

## 2. Слои

```
agent_api/ (Stage 6)  ui/ (Stage 3+)
        │                  │
        └──── measurements/ ────┐
                               ├── dsp/ ── units/
        signals/ ──────────────┘
        audio_io/ (Stage 2) ── hardware
        storage/ (Stage 2+)
        calibration/ (Stage 3+)
        sdm/ (Stage 7)
```

`dsp`, `signals`, `units`, `measurements` не импортируют `audio_io`, `ui`,
`agent_api`, `storage` или `sdm`. Это проверяется структурой пакета и будет
дополнено import-тестом при появлении слоёв.

## 3. Модули Stage 1

| Модуль | Ответственность |
|---|---|
| `audio_lab.units` | dBFS peak/RMS, dBc, dBV, PSD dBFS/Hz; опора полной шкалы |
| `audio_lab.dsp.windows` | окна, BH7 (Harris 1978), coherent gain, ENBW |
| `audio_lab.dsp.fft` | one-sided rFFT, амплитуда/фаза, бины DC/Nyquist |
| `audio_lab.dsp.psd` | one-sided PSD, бины, полосовая мощность, Parseval |
| `audio_lab.dsp.power` | RMS, AC RMS, DC, peak, crest, clipping |
| `audio_lab.dsp.fit` | sine-fit (известная/неизвестная f), гармонический LSQ |
| `audio_lab.signals.generate` | sine, multitone, white noise (seed), reference vector |
| `audio_lab.signals.quantize` | TPDF dither, явное квантование, clipping |
| `audio_lab.measurements.harmonics` | THD, THD+N, SNR, SINAD (fit и spectral) |

### Контракты

- `fs` — Гц, `n` — число отсчётов, все сигналы — 1-D `float64`.
- Уровни задаются как пиковая амплитуда/доля FS; dBFS явно peak или RMS.
- `rfft_spectrum` возвращает `Spectrum` с `freqs`, `bins`, `window`,
  `coherent_gain`, `enbw_*`; амплитуда — метод, а не «сырой |X|».
- `psd_periodogram` возвращает `PowerSpectralDensity`; полосы интегрируются
  методом `band_power` с биновой сеткой.
- `fit_sine` возвращает `SineFit`; `fit_harmonics` — `HarmonicFit`.
- `measure_harmonics` возвращает `HarmonicMeasurement` с явным `method`.

### Stage 2: audio I/O (mock + read-only WASAPI)

| Модуль | Ответственность |
|---|---|
| `audio_io.types` | `DeviceInfo`, `PcmFormat` (container/valid bits), `PcmBlock`, `CaptureResult`, `StreamStats`, `ChannelMode`, `FormatProbe` |
| `audio_io.pcm` | int16/int24/int32 packing, L/R/SUM/AVERAGE, output routing, clipping |
| `audio_io.clocks` | LSQ оценка дрейфа независимых клоков (ppm), без ресемплинга |
| `audio_io.mock` | детерминированный backend: capture/playback/loopback, underrun/overrun, latency |
| `audio_io.wasapi` | WASAPI exclusive через sounddevice/PortAudio, raw streams, `loopback` (оба потока в главном потоке), статусы |
| `audio_io.wdmks` | WDM-KS host API без WASAPI extra settings; 44.1-диагностика/обход нетранспарентного WASAPI-пути |

Инварианты: `int32` container не означает 32 valid bits; `valid_bits=None` до
проверки. На этом хосте PortAudio отвергает `RawOutputStream` из вторичного
Python-потока, поэтому одновременные потоки открывает `loopback` в главном
потоке. Реальные потоки требуют операторского подтверждения и не входят в
обычный CI.

### Stage 3A: измерительное ядро для ЦАП (реализовано)

| Модуль | Ответственность |
|---|---|
| `dsp.weighting` | аналитическое A-взвешивание IEC 61672-1, power-domain PSD |
| `measurements.spurs` | SFDR, дискретные спуры, исключение гармоник |
| `measurements.imd` | CCIF/SMPTE/DIN, LSQ-подгонка тонов и продуктов |
| `measurements.crosstalk` | L→R/R→L по sine-fit |
| `measurements.noise` | интегральный шум полосы, медианная PSD, A-weighting |
| `measurements.filters` | пульсации, −3 дБ, stopband |
| `calibration.voltage` | явный анкор полной шкалы в V RMS, dBFS↔V |
| `storage.records` | int32 PCM + JSON + SQLite, SHA-256, повторный расчёт |
| `experiments.profiles` | Sonata/AK4499EX, safety-limit, профиль стенда |
| `experiments.scenario` | декларативные шаги и валидация Nyquist/лимитов |
| `experiments.runner` | генерация → loopback → анализ → `MeasurementStore` |
| `cli` | `analyze`/`plan`/`run`/`selftest`; WASAPI только с `--allow-hardware` |

44.1/32, 48/32, 96/32, 192/32 и 384/32 подтверждены через WDM-KS после
32 бит, исправления L/R, refine-f0 и AES17-like notch. 384/32: THD+N −105.9 дБ,
SNR 115.3 дБ, АЧХ ripple 0.050 дБ, 80 кГц −1.31 дБ, 160 кГц −17.8 дБ,
crosstalk −138.1 дБ. WASAPI 44.1/НЧ-48/384 непригодны; использовать WDM-KS. WDM-KS не объявлен универсальным эталоном
и маркируется в записях.

`BenchProfile.stereo=False` означает параллельный/моно-кабель: сценарий не
добавляет crosstalk и валидация отклоняет такой шаг. После установки
дифференциального стерео-кабеля текущий стенд снова `stereo=True`; crosstalk
включён. Каналы были перепутаны, затем физически исправлены; сейчас
`channel_swap=False`. При необходимости runner умеет переставлять каналы
захвата перед анализом и записью. Tweak Cosmos нужно закрывать перед
аудио-прогоном: он блокирует одновременные WDM-KS потоки.

`BenchProfile.allowed_sample_rates` — текущая аппаратная блокировка частоты.
Для стенда Sonata → Cosmos задано `(384000,)`: сценарии с 44.1/48/96/192
отклоняются, даже если DUT/ADC формально умеют эти Fs.

Инварианты Stage 3A: IMD-знаменатель — суммарная мощность тонов; SFDR
исключает гармоники в пределах главного лепестка окна; PCM int32 имеет
масштаб `2**31−1`; 44.1/32 подтверждён на WDM-KS.

### Stage 3B: runner (реализовано на mock)

`DacMeasurementRunner` принимает `DacScenario`, генерирует сигнал для каждого
шага, вызывает `backend.loopback`, анализирует захват и сохраняет его в
`MeasurementStore`. Mock backend проверяет весь путь bit-exact. WASAPI-путь
требует `--allow-hardware`; первый реальный прогон — короткий, на низком
уровне. Runner не выполняет калибровку и не меняет настройки DUT.

### Будущие слои

- Stage 3C: реальный WASAPI smoke/full прогон, калибровка АЦП в вольтах, GUI
  реального времени (спектр, уровень, under/over/clip, статус стенда).
- Stage 4: независимая сверка с Multitone Analyzer на одинаковых PCM.
- Stage 5: полный sweep/АЧХ/ФЧХ/IMD-автоматизация, SQLite/HDF5-серии.
- Stage 6: MCP Python SDK, типизированные команды, безопасная остановка.
- Stage 7: импорт SDM-потока, PSD/NTF/STF/OOB/idle tones.

## 5. План Stage 1 (выполнен)

1. Инвентаризация среды и кандидатов, ADR стека.
2. Каркас пакета и фиксированные версии.
3. Signals/quantization.
4. Windows/FFT/PSD/power.
5. Sine/harmonic fit.
6. THD/THD+N/SNR/SINAD.
7. Reference vector и тесты по Fs/FFT/уровням/DC/clipping/phase/noncoherent/drift/noise.
8. Метрики, numerical limits, acceptance report.

## 6. Границы и риски

- Аппаратная часть отсутствует: все измерения Stage 1 синтетические;
  аппаратная проверка — **BLOCKED** до Stage 2.
- Текущий THD+N fit-метод **не является** заявлением о соответствии AES17;
  notch/фильтры и стандартизованная методика — Stage 3.
- Опорная полоса Stage 1 — полный Nyquist без DC; Stage 3 вводит 20 Гц–20 кГц
  как параметр и отдельную методику.
- Расширение `n_harmonics`/полосы меняет результаты; параметры должны
  сохраняться вместе с PCM и отчётом (Stage 2 storage).
- Любая замена верифицированного ядра требует регрессионных тестов и
  отдельного согласования (AGENTS.md §2).
