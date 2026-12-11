# Отчёт Stage 3A — измерительное ядро для ЦАП

**Дата:** 2026-12-10. **Статус:** реализовано, синтетические и файловые тесты
проходят; аппаратный runner, GUI и MCP не начаты.

## 1. Что реализовано

- `dsp/weighting.py`: аналитическое A-взвешивание IEC 61672-1 и power-domain
  приложение к PSD.
- `measurements/spurs.py`: SFDR, поиск дискретных спур, исключение гармоник,
  группировка главного лепестка окна.
- `measurements/imd.py`: CCIF, SMPTE, DIN и произвольный набор тонов/продуктов;
  LSQ-подгонка амплитуд и фаз; явный знаменатель `total_tone_power`.
- `measurements/crosstalk.py`: L→R/R→L по sine-fit, поддержка 2-D захвата.
- `measurements/noise.py`: интегральный шум полосы, медианная PSD, пик PSD,
  опциональное A-взвешивание.
- `measurements/filters.py`: пульсации passband, −3 дБ, stopband attenuation.
- `calibration/voltage.py`: явный анкор `full_scale_sine_rms_volts`, переходы
  dBFS↔V RMS/peak, без угадывания RMS/peak у «4.5 В».
- `storage/records.py`: int32 PCM + JSON + SQLite, SHA-256, `MeasurementRecord`,
  повторное чтение PCM.
- `experiments/profiles.py`: Sonata, AK4499EX, стенд Sonata→Cosmos; safety-limit.
- `experiments/scenario.py`: декларативные шаги THD/level, THD/frequency, noise,
  SFDR, CCIF, SMPTE, crosstalk, frequency response; валидация Nyquist/лимитов.
- `cli.py`: `analyze`, `plan`, `selftest`; console script `audio-lab`.

## 2. Команды и результаты

```powershell
python -m pytest -q
python -m pytest --cov=audio_lab --cov-report=term-missing -q
python -m audio_lab.cli selftest
python -m audio_lab.cli plan --profile ak4499ex --allow-loud --json-out plan.json
```

Фактически:

- **127 passed, 1 skipped** (hardware marker).
- Общее покрытие **76%**; `wasapi.py` 8% (потоковые ветки требуют железа).
- Новые модули: SFDR 86%, IMD 80%, crosstalk 80%, noise 92%, filters 81%,
  weighting 88%, calibration 98%, storage 89%, profiles 87%, scenario 88%,
  CLI 88%.
- `selftest` подтверждает эталон Stage 1: THD/THD+N/SNR в допусках.

Синтетические проверки:

- SFDR: спур −80 dBc уверенно находится, исключение H2/H3 работает.
- CCIF: продукт 2f1−f2 с амплитудой 1e−3 восстанавливается; IMD
  согласуется с аналитическим отношением мощностей.
- SMPTE: боковая полоса 6940 Гц восстанавливается.
- Crosstalk: −60 dB при амплитуде утечки 5e−4.
- Шум: интегральная RMS в полосе 20 Гц–20 кГц отличается от ожидаемой <2%;
  A-взвешенная RMS ниже невзвешенной.
- АЧХ: пульсации 3 дБ, −3 дБ на 10 Гц/20 кГц, stopband 30 дБ.
- Storage: PCM/JSON/SQLite round-trip, SHA-256, повторное чтение.

## 3. Ограничения

1. **44.1-семейство** остаётся частично подтверждённым: WASAPI-путь
   нетранспарентен, а в Cosmos нужно проверить PCM-фильтр и 2ch MODE. Это не
   блокирует Stage 3A; подробности — `docs/validation/44k1-validation.md`.
2. **Абсолютная калибровка** не выполнена: API готов, но напряжение RMS/peak
   и реальный анкор 4.5 В должен подтвердить оператор.
3. **IMD-нормирование** в текущей реализации — суммарная мощность продуктов
   к суммарной мощности тонов. Это явно записано; строгое соответствие
   AES17/SMPTE требует отдельного согласования.
4. **SFDR** исключает гармоники в пределах главного лепестка окна; спур,
   попавший в этот интервал, не будет показан как отдельный. Параметр
   `main_lobe_bins` документирован.
5. **Storage** хранит interleaved int32 PCM с масштабом `2**31−1`; WAV/BWF
   метаданные и HDF5 пока не реализованы.
6. **Нет аппаратного runner** для новых измерений: Stage 3A проверен на
   синтетике и файлах, а не на новом ЦАП.

## 4. Следующий шаг

1. ~~Добавить аппаратный runner~~ — реализован в Stage 3B, см.
   `docs/reports/stage3b-report.md`.
2. Подключить калибровку АЦП и абсолютные вольты.
3. После стабилизации компонентов — GUI в реальном времени: статус стенда,
   спектр, уровень, under/over/clip, температура/режим DUT (если доступны).
4. GUI не должен содержать DSP-логику; он читает те же записи и результаты.
