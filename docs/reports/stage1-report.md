# Отчёт Stage 1 — математическое ядро

**Дата:** 2026-12-10. **Статус:** Stage 1 реализован и проверен; ожидает
подтверждения приёмки. Stage 2 (аппаратура/WASAPI) **не начат**.

## 1. Что реализовано

- Генерация: синус, multitone, белый шум с фиксируемым seed, эталонный вектор
  H1…H4 + шум, TPDF dither, явное квантование с clipping.
- DSP: one-sided rFFT, окна (rect/Hann/Hamming/BH4/BH7), coherent gain, ENBW,
  one-sided PSD, полосовая мощность, RMS/AC RMS/DC/peak/crest, sine-fit,
  гармонический LSQ.
- Измерения: THD, THD+N, SNR, SINAD двумя путями (fit и spectral), dBFS/dBc/dBV,
  PSD dBFS/Hz.
- Reference: H1 −1 dBFS, H2/H3/H4 −100/−110/−120 dBc, шум −125 dBc;
  THD ≈ −99.5468 дБ, THD+N ≈ −99.5344 дБ, SNR = 125 дБ.
- Тесты: 90 passed, 0 failed; покрытие 85% строк (`pytest-cov`).

## 2. Файлы

Созданы:

```
pyproject.toml
README.md
src/audio_lab/__init__.py
src/audio_lab/units.py
src/audio_lab/dsp/{__init__,windows,fft,psd,power,fit}.py
src/audio_lab/signals/{__init__,generate,quantize}.py
src/audio_lab/measurements/{__init__,harmonics}.py
tests/{test_units,test_windows,test_signals,test_fft,test_psd,test_fit,test_power,test_measurements}.py
scripts/stage1_metrics.py
docs/decisions/ADR-001-stack.md
docs/reference/units-and-formulas.md
docs/reference/numerical-limits.md
docs/reference/architecture.md
docs/reports/stage1-report.md
```

Существующий репозиторий кода не содержал (только исходные документы/бинарники).
RTL/железо не менялись.

## 3. Выполненные команды

```powershell
python --version                     # 3.12.10
pip install scipy pytest             # scipy 1.18.1, pytest 9.2.0
pip install -e ".[test]"
python -m pytest -q                  # 90 passed
python -m pytest --cov=audio_lab --cov-report=term-missing -q   # 90 passed, 85%
python scripts/stage1_metrics.py
```

Версии: Python 3.12.10, NumPy 2.5.5, SciPy 1.18.1, pytest 9.2.0,
pytest-cov 7.1.0. Все зафиксированы в `pyproject.toml` (runtime — NumPy/SciPy,
test extra — pytest/pytest-cov).

## 4. Результаты измерений (фактические)

Reference 48 кГц, N=131072:

| Метрика | Ожидание | fit | spectral |
|---|---:|---:|---:|
| THD | −99.546770 дБ | −99.547117 | −99.547117 |
| THD+N | −99.534415 дБ | −99.534761 | −99.534776 |
| SNR | 125.000 дБ | 125.000131 | 125.005344 |
| SINAD | 99.534415 дБ | 99.534761 | 99.534776 |
| H2 | −100.000 dBc | −100.000819 | −100.000819 |
| H3 | −110.000 dBc | −109.996665 | −109.996665 |
| H4 | −120.000 dBc | −119.990010 | −119.990010 |

Прочее:

- уровни −1…−140 dBFS: max error **8.9e-15 дБ**;
- FFT 44.1/48/96/192/384 кГц × 64k/128k/256k/512k: max amplitude error **1.1e-16**;
- noncoherent ~904.08 Гц, BH7 + sine-fit: амплитуда −1.8e-10 дБ,
  частота −6.2e-8 Гц, фаза 2.7e-7 рад;
- PSD Parseval (rect): относительная ошибка **1.7e-16**;
- BH7: coherent gain 0.27105140069342, ENBW 2.631905 бина (1.927665 Гц при 48 кГц).

Численные ограничения и причины отличий — `docs/reference/numerical-limits.md`.

## 5. Исследование библиотек (ADR)

Кратко (детали и ссылки — `docs/decisions/ADR-001-stack.md`):

- **pyfar 0.8.1, MIT** — 63 файла тестов, FFT-обёртка использует SciPy; Beta,
  тяжёлые зависимости. Не runtime; возможен опциональный cross-check.
- **phonometry 4.0.1, MIT + EASA-ANP** — 258 записей тестов, CI `python-app.yml`;
  кандидат Stage 3 для A-weighting, не Stage 1.
- **Chirplab, MIT** — нет каталога tests, только build-workflow; reference only.
- **Phonalyser, AGPL-3.0** — tests отсутствуют; код не включался (copyleft).
- **MeasureLab, Unlicense/public domain** — приложение Rust/Python, 4 Rust-теста;
  reference only.
- **Multitone Analyzer** — закрытый бинарник, без исходников/лицензии/тестов;
  только Stage 4 comparative.
- **Выбрано:** NumPy + SciPy (BSD-3) + pytest/pytest-cov (MIT); собственные
  FFT/PSD/окна не писались. BH7 — коэффициенты Harris 1978 через
  `scipy.signal.windows.general_cosine` (с модулями коэффициентов).

## 6. Блокеры

- Аппаратная часть (ADC Cosmos, Sonata, WASAPI, калибровка, реальный шум,
  джиттер/дрейф клоков) **BLOCKED** — Stage 2 не начат по регламенту.
- Нет GUI, MCP, storage, CLI: это следующие этапы, не Stage 1.
- Текущий THD+N fit — не заявление о соответствии AES17; notch/фильтры и
  стандартизованная методика — Stage 3.
- Reference Stage 1 считается в полной полосе Nyquist без DC; полоса
  20 Гц–20 кГц — параметр Stage 3.

## 7. Решения, требующие подтверждения

1. Принять стек: NumPy 2.5.5 + SciPy 1.18.1, без pyfar runtime.
2. Принять BH7 как Harris-1978 через `general_cosine` с модулями коэффициентов.
3. Принять reference-вектор и допуски: THD 0.01 дБ, THD+N 0.02 дБ,
   SNR 0.05 дБ, SINAD 0.02 дБ; уровни 0.01 дБ.
4. Принять полосу Stage 1 «полный Nyquist без DC»; 20 Гц–20 кГц — Stage 3.
5. Нужен ли опциональный pyfar cross-check в тестах (дополнительные dev-зависимости)?
6. Для Stage 3: phonometry vs собственная реализация A-weighting по IEC 61672
   (лицензия EASA-ANP требует отдельного решения).

## 8. Критерии приёмки Stage 1

- [x] `pytest` проходит (90/90).
- [x] Формулы, единицы, допуски, тестовые векторы опубликованы
      (`docs/reference/units-and-formulas.md`, `docs/reference/numerical-limits.md`).
- [x] Независимые аналитические эталоны: THD из амплитуд, формулы окон/ENBW,
      Parseval, fit vs spectral; тестируемая функция не используется как эталон.
- [x] Уровни −1…−140 dBFS, Fs 44.1…384 кГц, FFT 64k…512k, DC, clipping,
      phase, noncoherent, drift, noise — покрыты тестами.
- [x] Детерминированные ошибки ≤0.01 дБ; стохастические допуски обоснованы.
- [x] Лицензии и тестовое покрытие кандидатов проверены и задокументированы.
- [ ] Подтверждение заказчика на принятие Stage 1 и решения из §7.

## 9. Следующий этап

Stage 2 (WASAPI exclusive, mock backend, захват/воспроизведение, контроль
underrun/clipping/дрейфа, сырые PCM) **не начат**. После подтверждения Stage 1
и решений §7 будет подготовлен отдельный план Stage 2 с критериями приёмки.
