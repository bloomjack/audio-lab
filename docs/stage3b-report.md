# Отчёт Stage 3B — аппаратный runner

**Дата:** 2026-12-11. **Статус:** runner реализован и проверен на mock;
реальный WASAPI-прогон не выполнялся.

## 1. Что реализовано

- `experiments/runner.py`:
  - `RunnerConfig` с устройствами, dtype, duration/settle/tail, safety;
  - `DacMeasurementRunner.run(scenario)`;
  - генерация сигналов для thd-vs-level, thd-vs-frequency, noise, SFDR,
    CCIF, SMPTE, crosstalk, frequency response;
  - анализ каждого захвата Stage 3A;
  - сохранение каждого захвата в `MeasurementStore`;
  - отдельная summary-запись для частотной характеристики.
- `MockBackend.loopback`: bit-exact play → capture для проверки runner без
  железа.
- CLI `audio-lab run`:
  - `--backend mock` — безопасный прогон;
  - `--backend wasapi` — только с `--allow-hardware`;
  - `--scenario` — JSON из `audio-lab plan` или `--profile`;
  - `--store`, `--run-label`, `--duration`, `--settle`, `--allow-loud`.

## 2. Проверка

```powershell
python -m pytest -q
python -m pytest --cov=audio_lab --cov-report=term-missing -q
```

- **138 passed, 1 skipped** (hardware marker).
- Общее покрытие **78%**, `experiments/runner.py` — **87%**.
- Mock end-to-end для 48 кГц:
  - 20 записей: 4 уровня + 5 частот + noise + SFDR + CCIF + SMPTE +
    crosstalk + 5 точек АЧХ + summary;
  - PCM/JSON/SQLite записаны, summary читается обратно;
  - `audio-lab run --backend mock` завершается с кодом 0.
- WASAPI без `--allow-hardware` возвращает структурированную ошибку и код 2.

## 2a. 44.1 кГц: первый реальный прогон (2026-12-11)

**Текущий стенд Sonata/Cosmos зафиксирован на 44.1 кГц**; профиль
`COSMOS_ADC_4V5` запрещает другие Fs. Все 48/96/192/384 результаты ниже —
исторические, полученные до фиксации.

- WASAPI 44.1 непригоден: при −60 dBFS фундаментал −73.3 dBFS, residual
  2.6e−4, SNR −4.7 дБ; int16/int24/int32 одинаково плохи. При 48 кГц тот же
  тракт даёт −67.31 dBFS, residual 3.0e−6, SNR 40.0 дБ.
- WDM-KS 44.1 при −60 dBFS даёт −67.32 dBFS, residual 3.93e−6, SNR 37.8 дБ;
  тон чистый. Добавлен `WdmKsBackend` и `--backend wdmks`.
- После 32 бит, исправления L/R, refine-f0 и AES17-like notch:
  1 кГц THD **−106.29 дБ**, THD+N **−104.54 дБ**, SNR **109.14 дБ** на −1 dBFS
  (совпадение с Multitone <1 дБ); на −20 dBFS THD −117.58, THD+N −92.57,
  SNR 92.83. Шум пола −118.90 dBFS (A-weighted −121.32).
  16-битные THD/SNR считать недействительными.
- АЧХ 44.1 ровная: 20 Гц/100 Гц/1 кГц/10 кГц/20 кГц =
  −21.25/−21.23/−21.21/−21.20/−21.17 dBFS; ripple **0.083 дБ**, точек −3 дБ
  нет. Мнимый спад 7.5 дБ был артефактом фиксированной f0; фильтр не менять.
- `channel_swap=False`; crosstalk **−131.41 дБ L→R / −137.09 дБ R→L**
  (WDM-KS). Crosstalk подтверждён.
- WDM-KS одновременно не стартует, пока открыт Tweak Cosmos; его нужно
  закрыть перед прогоном. 44.1/32 подтверждён.
- Детали: `docs/44k1-validation.md`; данные: `measurements/store/`.

## 2b. Сверка с Multitone Analyzer

Multitone v1.2.19 на том же стенде (44.1/32 WASAPI, 1 кГц, −1.26 dBFS)
показывает THD+N **0.000666%** (−103.5 дБ), SNR **109.8 dB**, SFDR 105.7 dB,
ENOB 17.6 бит. Это подтверждает, что 44.1/32 железо работает.

Наш WDM-KS после refine-f0 + AES17-like notch при −1 dBFS даёт THD **−106.29 dB**,
THD+N **−104.54 dB**, SNR **109.14 dB** — совпадение с Multitone <1 dB.
Метод добавлен в `measure_harmonics(method="notch")`; time-domain SNR больше
не используется для 44.1. Наш WASAPI 44.1-путь всё ещё даёт −7.4 дБ и
residual ~0.5; WDM-KS использовать до исправления WASAPI.

## 2c. 48 кГц

Текущий стенд переведён на 48/32. WDM-KS, 1 кГц:
−1 dBFS — THD+N **−105.12 дБ**, SNR **111.52 дБ**; −20 dBFS — THD
−123.46, THD+N −94.92, SNR 95.24. Шум пола −121.43 dBFS (A-weighted −123.59).
АЧХ 20 Гц–20 кГц ровная, ripple **0.068 дБ**, −3 дБ нет. IMD CCIF −112.31,
SMPTE −100.70; crosstalk −139.43 дБ. Подробно: `docs/48k-validation.md`.

WASAPI 48 даёт НЧ-спад (20/100 Гц), поэтому 48 тоже измерять через WDM-KS.

## 2d. 96 кГц

Текущий стенд переведён на 96/32. WDM-KS, 1 кГц:
−1 dBFS — THD+N **−105.88 дБ**, SNR **115.63 дБ**; −20 dBFS — THD
−123.33, THD+N −98.48, SNR 98.81. Шум −121.39 dBFS (A −123.50).
АЧХ ровная до 40 кГц, ripple **0.035 дБ**; IMD CCIF −106.22, SMPTE −85.44;
crosstalk −139.90 дБ. Подробно: `docs/96k-validation.md`.

## 2e. 192 кГц

Текущий стенд переведён на 192/32. WDM-KS, 1 кГц:
−1 dBFS — THD+N **−105.88 дБ**, SNR **115.63 дБ**; −20 dBFS — THD
−124.17, THD+N −98.49, SNR 98.80. Шум −121.51 dBFS (A −123.64).
АЧХ 20 Гц–20 кГц ripple **0.034 дБ**, 80 кГц −0.87 дБ; IMD CCIF −118.24,
SMPTE −102.82; crosstalk −143.20 дБ. Подробно: `docs/192k-validation.md`.

## 2f. 384 кГц

Текущий стенд переведён на 384/32. WDM-KS, 1 кГц:
−1 dBFS — THD+N **−105.90 дБ**, SNR **115.26 дБ**; −20 dBFS — THD
−124.82, THD+N −98.07, SNR 98.39. Шум −121.44 dBFS (A −123.59).
АЧХ 20 Гц–20 кГц ripple **0.050 дБ**, 80 кГц −1.31 дБ, 160 кГц −17.8 дБ;
IMD CCIF −120.66, SMPTE −96.21; crosstalk −138.12 дБ.
Подробно: `docs/384k-validation.md`.

## 3. Ограничения

1. WASAPI 44.1 не принят: уровень/residual не совпадают с Multitone; для 44.1
   использовать WDM-KS. 48/96/192/384 — исторические, не текущая конфигурация.
2. Runner не выполняет абсолютную калибровку: результаты относительные, пока
   не задан `VoltageCalibration`.
3. 44.1/32 подтверждён; 88.2/176.4 и AK4499EX не проверялись.
4. `run` загружает сценарий по имени bench-профиля; произвольный новый профиль
   нужно сначала добавить в `experiments/profiles.py`.
5. Нет resume/очереди и GUI; каждая запись завершается отдельно.

## 4. Следующий шаг

1. 384/32 подтверждён в полосе 20 Гц–20 кГц; 768 кГц не проверялся.
2. Сравнить 48 кГц с Multitone и `hardware_loopback.py`.
3. После стабильного runner — GUI реального времени, который читает
   `MeasurementStore` и статус потоков, не содержит DSP-логики.
