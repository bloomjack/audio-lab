# Stage 3D — базовый аудиоанализатор (P0, первый инкремент)

**Дата:** 2026-12-11. **Статус:** P0-ядро и runner-интеграция начаты;
Stage 3D не закрыт.

## 1. Реализовано

| Модуль | Реализация |
|---|---|
| Level/DC | `measurements.level.measure_level`: RMS, peak, p-p, crest, DC, dBFS, clip count, optional V RMS |
| Harmonics | `measure_harmonics(n_harmonics=20)` — H2–H20 для fit/spectral/notch |
| DNR/linearity/ENOB | `measure_dnr`, `measure_linearity`, `estimate_enob` |
| Multitone | `measure_multitone`: joint LSQ, residual, crest, grid collisions, clock-ratio refine |
| Bandwidth | `measure_band_power`, `measure_cumulative_bands`, A-weighting |
| Runner | новые kinds: `level`, `dnr`, `multitone`, `bandwidth` |
| Storage/CLI | сохраняется PCM/JSON/SQLite через общий runner |

## 2. Определения

- Уровень: 0 dBFS = синус с peak 1.0; `rms_dbfs = 20log10(rms/(1/√2))`.
- DC в dBFS — относительно peak 1.0; знак сохраняется в поле `dc`.
- DNR: `-noise_dbfs_rms` при указанном уровне тона; уровень тона
  возвращается отдельно, DNR нельзя сравнивать при разных уровнях.
- THD(H2..Hn): сумма гармоник / фундаментал; H2–H20.
- ENOB: `(SINAD - 1.76)/6.02`; это не valid bits.
- Multitone: joint LSQ по заданной сетке; residual — всё, что не попало в
  сетку; `collisions` — пары ближе 2 FFT-бин.
- Bandwidth: интеграл PSD в произвольных полосах; `total_fraction`
  относительно всей не-DC полосы до Nyquist.

## 3. Аппаратный smoke 176.4/32

`measurements/stage3d-core-176400-v2.json`, WDM-KS, 2 с:

- Level −20 dBFS, 1 кГц: RMS −21.21 dBFS, peak −21.13 dBFS,
  crest 3.09 dB, DC −62.5 dBFS, clipping 0.
- DNR при −60 dBFS: **119.47 dB** (noise −119.47 dBFS RMS).
- Multitone 1/2/5 кГц: уровни −30.74 dBFS/тон, residual **−84.55 dBFS**,
  clock ratio 1.0000077.
- Bandwidth 20–1000/1000–10000/10000–20000 Гц: шумовые полосы
  −132.4/−123.0/−121.7 dBFS RMS; cumulative работает.

## 4. Тесты

- **151 passed, 1 skipped**.
- Добавлены: level/DC/calibration, H2–H20, DNR/linearity/ENOB,
  multitone fit/collisions, band power/cumulative, runner kinds.

## 5. Не закрыто

- H2–H20: нет флагов alias/out-of-band и явной фазы относительно reference.
- Multitone: нет crest-factor оптимизации и маскирования продуктов;
  collisions только по сетке, не по IMD-продуктам.
- DNR: методика AES17-like, не certified; уровень/полоса должны быть
  зафиксированы в отчёте.
- Level: калиброванные V/dBV/dBu только через `VoltageCalibration`;
  текущий стенд — N/A (нет AC-эталона).
- CLI `analyze` пока не имеет отдельных подкоманд для level/DNR/multitone/
  bandwidth; используется runner.
- P1: IMD/crosstalk sweep, jitter, time response — не начаты.
- Stage 3D acceptance не заявлена.
