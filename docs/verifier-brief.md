# audio-lab — краткая справка для верификатора

**Дата:** 2026-12-11. **Версия:** Stage 3B. **Назначение:** измерение и
документирование аналогового тракта ЦАП → АЦП.

## 1. Что это

`audio-lab` — Python-комплекс для генерации тестовых сигналов, захвата через
АЦП, измерений, хранения сырых данных и воспроизводимых отчётов.

Текущий стенд:
- ЦАП: TempoTec Sonata BHD Pro;
- АЦП: E1DA Cosmos ADC PCM32/384;
- текущий режим: **384 кГц, 32 бита**, стерео-кабель L/R;
- транспорт: **WDM-KS** (WASAPI 44.1/НЧ-48/384 непригодны);
- `TweakCosmosQT.exe` во время измерения должен быть закрыт.

## 2. Поддерживаемые режимы

| Fs | Статус |
|---:|---|
| 44.1 / 48 / 88.2 / 96 / 176.4 / 192 / 384 кГц | THD/SNR/АЧХ подтверждены на WDM-KS |
| IMD 88.2 / 176.4 | не принят: хуже и менее стабилен |
| 768 кГц | не поддерживается текущими устройствами |
| 160 кГц на 384 | измерено, спад −17.8 дБ (ограничение тракта) |

Профиль стенда жёстко задаёт разрешённую Fs; сценарии на других Fs
отклоняются.

## 3. Функциональные возможности

### Измерения
- THD, THD+N, SNR, SINAD;
- AES17-like notch SNR/THD+N;
- REW RTA cross-check только 176.4/32 (THD+N −81.4, SNR 81.4; не Pro, sweep недоступен);
  REW API Fs до 192 — 384 проверен только audio-lab WDM-KS;
- DC offset Cosmos ~−62.5 dBFS, сохраняется с отключёнными входами — внутри АЦП; для AC включать high-pass, не считать шумом;
- SFDR и таблица спур;
- Level/DC, H2–H20, DNR/linearity/ENOB (P0 core);
- multitone и bandwidth (P0 core);
- IMD CCIF, SMPTE, DIN;
- crosstalk L→R / R→L;
- шум полосы, медианная PSD, A-weighting;
- АЧХ: ripple, −3 дБ, stopband;
- phase response (относительная, после удаления общей задержки);
- drift клоков по тону;
- round-trip latency — **BLOCKED**: нет синхронизированного маркера/меток callback.

### Цифровой тракт
- sine, multitone, шум, TPDF-дизер, квантование;
- int16/int24/int32 PCM;
- BH7-окно, rFFT, PSD;
- refine-f0 для дрейфа клоков;
- L/R/SUM/AVERAGE, clipping, under/overrun.

### Хранение и воспроизводимость
- сырой int32 PCM;
- JSON-метаданные: Fs, формат, уровень, окно, параметры, версия, стенд;
- SQLite-индекс;
- SHA-256 PCM;
- повторный расчёт из сохранённого PCM.

### Сценарии и CLI
- профили Sonata/AK4499EX;
- декларативные шаги THD/level, THD/frequency, noise, SFDR, IMD,
  crosstalk, frequency response;
- mock/WASAPI/WDM-KS runner;
- CLI: `analyze`, `plan`, `run`, `selftest`.

## 4. Подтверждённые результаты

384/32, WDM-KS, 1 кГц:

| Параметр | Значение |
|---|---:|
| THD, −1 dBFS | −106.42 дБ |
| THD+N, −1 dBFS | −105.90 дБ |
| SNR, −1 dBFS | 115.26 дБ |
| THD, −20 dBFS | −124.82 дБ |
| THD+N, −20 dBFS | −98.07 дБ |
| SNR, −20 dBFS | 98.39 дБ |
| Шум 20 Гц–20 кГц | −121.44 dBFS |
| A-weighted шум | −123.59 dBFS |
| Ripple 20 Гц–20 кГц | 0.050 дБ |
| Crosstalk | −138.12 дБ |
| IMD CCIF | −120.66 дБ |
| IMD SMPTE | −96.21 дБ |

44.1/32 сверен с Multitone Analyzer: THD+N −103.5 дБ, SNR 109.8 дБ;
наш WDM-KS + refine-f0 + AES17-like notch дал −104.54 / 109.14 дБ, совпадение
в пределах 1 дБ.

## 5. Ограничения и статус

**CONFIRMED**
- 44.1/48/88.2/96/176.4/192/384 на WDM-KS;
- 384/32: THD/THD+N/SNR, АЧХ до 20 кГц, crosstalk, IMD;
- хранение PCM/JSON/SQLite и повторный расчёт.

**HYPOTHESIS / WIP**
- drift ~1.1 ppm (суммарный DAC+ADC, не разделён);
- phase response — только относительная, абсолютная не калибрована;
- software PCM-codec int16/24/32: exact; golden PCM 7 Fs passed (см. `docs/golden-pcm.md`);
- physical digital loopback/valid bits: **BLOCKED/DEFERRED**;
- round-trip latency — BLOCKED (нет синхро-маркера/меток).

**NOT CHECKED / PARTIAL**
- 88.2/32 и 176.4/32: THD/SNR/АЧХ подтверждены; IMD не принят;
- 160 кГц — ограничение тракта, не полная полоса 384;
- абсолютная калибровка в вольтах — **NOT_APPLICABLE** (AC-эталона не будет);
- GUI/MCP.

**Не использовать**
- WASAPI для 44.1/НЧ-48/384;
- 16-битные данные для THD/SNR;
- результаты при открытом Tweak Cosmos;
- параллельный/моно-кабель для crosstalk.

## 6. Быстрая проверка

```powershell
python -m pytest -q
python -m audio_lab.cli selftest
python -m audio_lab.cli plan --profile sonata-cosmos --sample-rates 384000 --json-out plan.json
python -m audio_lab.cli run --scenario measurements\scenario-384k-validation.json `
  --backend wdmks --allow-hardware --store measurements\store `
  --run-label verifier-384 --duration 2.0 --settle 0.5 --play-tail 0.5
```

Ожидаемо: **154 passed, 1 skipped**; при 384/32 1 кГц THD+N около
−105.9 дБ, SNR около 115 дБ.

## 7. Документы и данные

- `docs/44k1-validation.md` … `docs/384k-validation.md` — отчёты по Fs.
- `docs/384k-timing.md` — drift/latency/valid bits.
- `docs/golden-pcm.md` — golden PCM + software codec loopback.
- `docs/stage3a-report.md`, `docs/stage3b-report.md` — реализация.
- `docs/stage3c-report.md`, `docs/stage3c-aes17-options.md` — Stage 3C/варианты AES17.
- `measurements/store/` — PCM + JSON + SQLite.
- `changelog/` — история изменений.
