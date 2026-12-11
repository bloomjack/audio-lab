# Stage 3C — отчёт о метрологической верификации (начало)



**Дата:** 2026-12-11. **Статус:** 3C.1/3C.2 частично; 3D+ не начаты.

**Владельцу:** требуется решение по калибровочному оборудованию и AES17.



## 1. Baseline



- Python 3.12.10, NumPy 2.5.5, SciPy 1.18.1, sounddevice 0.5.6,

  pytest 9.2.0, pytest-cov 7.1.0.

- До Stage 3C: **141 passed, 1 skipped**. После offline-добавлений:

  **145 passed, 1 skipped**.

- `selftest` проходит: THD −99.5471, THD+N −99.5348, SNR 125.0001 dB.

- Git-репозитория нет; commit hash отсутствует. Контроль — PCM SHA-256.

- Контрольные PCM: `measurements/store/384k-long32-...-01/-02`.



## 2. Инвентаризация



Матрица: `docs/reference/stage3c-inventory.md`. Кратко:

- CONFIRMED: хранение PCM/JSON/SQLite, единицы, FFT/PSD формулы, THD/SNR,

  WDM-KS 44.1/48/96/192/384, drift ~1 ppm.

- PARTIAL: status enum, provenance (нет полного firmware/device ID), safety

  (нет graceful mute/stop), A-weighting (ревизия стандарта не закреплена).

- PARTIAL: software codec/golden PCM PASS; physical bit-perfect/valid bits BLOCKED.
- BLOCKED/UNVERIFIED: V/count калибровка, physical digital loopback, latency.

- 88.2/32 и 176.4/32: THD/SNR/АЧХ подтверждены; IMD не принят.



## 3. Проверка THD+N на одном PCM



Аудит: `scripts/stage3c_thdn_audit.py`,

`measurements/stage3c-thdn-audit.json`.



384/32, 1 кГц, notch 250 Гц:



| Уровень | THD | SNR | THD+N | THD+N из THD+SNR | Δ |

|---:|---:|---:|---:|---:|---:|

| −20 dBFS | −124.82 | 98.39 | **−98.07** | −98.38 | **+0.31 dB** |

| −1 dBFS | −106.42 | 115.26 | **−105.90** | −105.89 | −0.01 dB |



Причина расхождения на −20 dBFS:

- `THD+N` (notch только по фундаменталу) включает **шум внутри полос

  исключения H2–H4** и гармоники выше H4;

- `THD(H2–H4)` и `SNR` эти компоненты не включают;

- поэтому `THD+N` не равен `THD ⊕ SNR` при наличии такого шума.

  Это не ошибка формулы и не подгонка: THD+N определён как остаток после

  notch фундаментала, а THD и SNR — как отдельные компоненты.



На −1 dBFS разница мала (−0.01 dB), потому что THD доминирует и

исключённые полосы содержат мало энергии.



## 4. Что проверено



- FFT coherent gain/ENBW: формулы и тесты (`test_windows.py`).

- PSD Parseval/one-sided, DC/Nyquist: `test_psd.py`.

- THD/THD+N/SNR/SINAD: fit и spectral; reference Stage 1.

- Sine fit с refine f0; notch-метод помечен **AES17-like**, не certified.

- A-weighting: аналитическая кривая, тест 1 кГц/0/10 кГц; ревизия стандарта

  не закреплена.

- Offline tests добавлены: non-finite, zero, odd N, THD+N≠THD+SNR.

- Stage 4A/4B и последующие не начаты.



## 5. Решения владельца (2026-12-11)



1. **AC-эталон/DMM не будет.** Абсолютная калибровка V/count для текущего

   стенда — **NOT_APPLICABLE**; выдаются только относительные dBFS.

   `VoltageCalibration` остаётся API для будущего эталона.

2. **Physical digital loopback/контрольный поток отложен.** Software PCM-codec
   int16/24/32 и golden PCM 7 Fs — **PASS**; физический bit-perfect/valid bits
   — **BLOCKED/DEFERRED**; активность младших бит не считать доказательством.
   См. `docs/reference/golden-pcm.md`.

3. **Синхронизированного маркера/меток callback нет.** Абсолютный

   round-trip latency — **BLOCKED**; xcorr-результат не использовать.

   Reported PortAudio latency — только информационно.

4. **AES17:** текущий метод остаётся **AES17-like**. Варианты:

   `docs/decisions/stage3c-aes17-options.md`; рекомендация — оставить A до получения

   текста стандарта, B — после согласования ревизии.

5. **88.2:** подтверждён на WDM-KS после закрытия Multitone (он держал

   WDM-KS endpoint). 1 кГц −1 dBFS: THD+N −105.46, SNR 112.21; АЧХ

   ripple 0.036; crosstalk −135.3. Multitone SNR 112.2 — совпадение.

   IMD на 88.2 хуже (CCIF −74.5, SMPTE −57.5) — повторно проверить.

   176.4/32 подтверждён по THD/THD+N/SNR/АЧХ (THD+N −105.43, SNR 111.95,
   ripple 0.035, crosstalk −143.0); IMD 88.2/176.4 стабильно хуже и не
   принят. См. `docs/validation/88k-validation.md`, `docs/validation/176k-validation.md`.



## 6. Статус



- 44.1/48/88.2/96/176.4/192/384 — THD/SNR/АЧХ подтверждены.
- 88.2/32 и 176.4/32: IMD стабильно хуже 96/192/384 и пока не принят.
- V/count N/A; software codec/golden PCM PASS; physical bit-perfect/valid bits и latency BLOCKED.

- Stage 3D+ не начинать до отчёта и подтверждения владельца.

