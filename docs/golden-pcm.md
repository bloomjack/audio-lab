# Golden PCM и цифровой loopback (offline)

**Статус:** golden PCM и **программный** PCM-codec loopback реализованы.
Физический цифровой loopback через железо по-прежнему не выполнен.

## 1. Golden PCM

Команда:

```powershell
python scripts\golden_pcm.py --root measurements\golden --report measurements\golden-report.json
```

Создаются моно int32 PCM по Fs:

- 44.1 / 48 / 88.2 / 96 / 176.4 / 192 / 384 кГц;
- N = 131072;
- H1 −1 dBFS, H2/H3/H4 −100/−110/−120 dBc, noise −125 dBc;
- каждый файл: `measurements/golden/golden_ref_<Fs>.pcm32` + JSON с SHA-256,
  f0, expected THD/THD+N/SNR.

Проверка:

- все 7 Fs: **passed**;
- THD ≈ −99.546 дБ, THD+N ≈ −99.534 дБ, SNR ≈ 125.000 дБ;
- peak −1.0 dBFS, clipping 0.

Это проверяет DSP и хранение/чтение PCM на детерминированных векторах.

## 2. PCM-codec loopback

`pcm_codec_loopback()` проверяет exact round-trip:

- int16: edge-коды и random 4096;
- int24: edge/random;
- int32: edge/random;
- `codes_to_bytes` → `bytes_to_codes` без потерь.

Результат: `int16/int24/int32 = true`.

Это **программный** codec loopback. Он не доказывает bit-perfect через
USB/SPDIF/FPGA: для этого нужен физический цифровой путь или контрольный
цифровой поток.

## 3. Ограничения

- Аналоговый loopback не доказывает bit-perfect.
- Valid bits всё ещё не сертифицированы; low bits активны, но это не ENOB.
- Для физического digital loopback нужен цифровой интерфейс/FPGA/SPDIF
  или файл, прошедший через DUT без аналога.
- Golden PCM — эталон программного тракта, не эталон АЦП/ЦАП.

## 4. Артефакты

- `measurements/golden/` — PCM + JSON.
- `measurements/golden-report.json` — отчёт.
- `tests/test_golden_pcm.py` — тесты.
