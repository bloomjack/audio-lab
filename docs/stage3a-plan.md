# Stage 3A — измерительное ядро для исследования ЦАП

**Статус:** реализовано 2026-12-10. GUI/MCP не входят. 44.1-семейство Sonata
не блокирует развитие ПО.

## 1. Контекст

- Временный источник — TempoTec Sonata BHD Pro; целевой DUT — AK4499EX.
- E1DA Cosmos ADC не имеет пользовательских настроек DPLL/clock; при этом в
  Tweak Cosmos есть PCM-фильтр и 1ch/2ch MODE. 44.1-вопрос относится к
  настройкам тракта, а не к DSP-ядру.
- ПО должно быть source-agnostic: один и тот же сценарий анализа должен
  работать с Sonata сейчас и с платой AK4499EX после её получения.

## 2. Объём Stage 3A

1. Расширенные измерения: SFDR, IMD (CCIF/SMPTE/DIN), crosstalk, шум,
   A-weighting, сводка АЧХ/ФЧХ/фильтров.
2. Калибровка: явный анкор полной шкалы в вольтах RMS; без угадывания
   «4.5 В — это RMS или peak».
3. Хранение: сырой int32 PCM, JSON-метаданные, SQLite-индекс, SHA-256,
   повторный расчёт из PCM.
4. Профили стенда: Sonata + Cosmos, будущий AK4499EX; safety-limit.
5. Сценарии: декларативный план THD/level, THD/frequency, noise, SFDR, IMD,
   crosstalk, frequency response.
6. CLI: `analyze`, `plan`, `selftest`; без открытия аппаратных потоков.

## 3. Файлы

```text
src/audio_lab/dsp/weighting.py
src/audio_lab/measurements/spurs.py
src/audio_lab/measurements/imd.py
src/audio_lab/measurements/crosstalk.py
src/audio_lab/measurements/noise.py
src/audio_lab/measurements/filters.py
src/audio_lab/calibration/voltage.py
src/audio_lab/storage/records.py
src/audio_lab/experiments/profiles.py
src/audio_lab/experiments/scenario.py
src/audio_lab/cli.py
tests/test_stage3_measurements.py
tests/test_stage3_calibration.py
tests/test_stage3_storage.py
tests/test_stage3_profiles.py
tests/test_stage3_cli.py
```

## 4. Критерии приёмки

- [x] синтетические эталоны SFDR/IMD/crosstalk/noise/АЧХ проходят;
- [x] все результаты можно пересчитать из сохранённого PCM и JSON;
- [x] CLI выдаёт структурированный JSON и ненулевой код при ошибке;
- [x] профили Sonata/AK4499EX разделены, safety-limit проверяется;
- [x] 44.1-семейство Sonata помечено как `source_limited`, не как ошибка ПО;
- [x] нет скрытого ресемплинга/микширования в анализе файлов;
- [x] полный pytest проходит.

## 5. Что не входит

- Автоматическое открытие WASAPI-потоков и проигрывание сигналов (Stage 5).
- Абсолютная калибровка без известного напряжения (нужен оператор/эталон).
- GUI и MCP (после стабилизации компонентов).
- Нормирование IMD строго по AES17/SMPTE: текущая формула явно записана.
