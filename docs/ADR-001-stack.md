# ADR-001 — стек математического ядра

**Статус:** принято для Stage 1. **Дата:** 2026-12-10.  
**Среда:** Windows 11, Python 3.12.10, NumPy 2.5.5, SciPy 1.18.1, pytest 9.2.0.

## 1. Контекст

Stage 1 требует воспроизводимого DSP-ядра в float64: генерация, FFT/rFFT, окна,
PSD, RMS, полосы, гармоники, sine-fit и эталонные тесты. Нужны проверенные
реализации, точные соглашения dBFS и отсутствие зависимости DSP от GUI,
аппаратуры и ИИ. Аппаратная часть (Stage 2+) в этой стадии не разрабатывается.

AGENTS.md требует перед подключением сторонних проектов проверить исходники,
лицензию, актуальность, тесты, API и численные ограничения. Кандидаты:
pyfar, Phonalyser, phonometry, Chirplab, MeasureLab. Multitone Analyzer —
сравнительный инструмент, не эталон.

## 2. Решение

**Runtime-стек:** только NumPy и SciPy.

- `numpy==2.5.5` (BSD-3-Clause) — массивы, LSQ, генерация.
- `scipy==1.18.1` (BSD-3-Clause) — `scipy.fft`, `scipy.signal.periodogram`,
  `scipy.signal.windows`, `scipy.optimize.minimize_scalar`,
  `scipy.signal.detrend`, `scipy.signal.chirp`, `scipy.signal.hilbert`.
- `pytest==9.2.0` (MIT), `pytest-cov==7.1.0` (MIT) — только тесты.

**Собственные алгоритмы не пишутся там, где есть проверенная реализация.**
FFT, оконные генераторы, PSD, оптимизация и detrend делегированы SciPy.
Собственными остаются только предметные соглашения и тонкие обёртки:
единицы dBFS/dBc, нормировка one-sided PSD, bin-центричная интеграция полос,
sine-fit, формулы THD/THD+N/SNR. Они покрыты независимыми аналитическими
проверками.

**Blackman-Harris 7-term:** SciPy `blackmanharris` — это 4-term и не подходит.
Используется `scipy.signal.windows.general_cosine` с опубликованными
коэффициентами Harris (1978). Важно: SciPy сам применяет чередующийся знак,
поэтому передаются **модули** коэффициентов (`BH7_MAGNITUDES`); тест проверяет
центр окна = 1, концы ≈ 0, ENBW и симметрию. Источник коэффициентов —
F. J. Harris, Proc. IEEE 66(1), 1978 (7-term таблица).

## 3. Проверка кандидатов

Данные собраны 2026-12-10 из PyPI JSON, GitHub API/raw и исходников.

| Кандидат | Версия / лицензия | Тесты / CI | Что проверено | Решение |
|---|---|---|---|---|
| **pyfar** | 0.8.1 / **MIT** | 63 файла в `tests/`; отдельного test-workflow в `.github/workflows` нет (есть release/issue workflows) | `pyfar/dsp/fft.py`: `rfft` использует `scipy.fft.rfft`; `tests/test_fft.py` 486 строк, ортогональность/нормировки | **Не runtime.** Beta, тяжёлые зависимости (`matplotlib`, `soundfile`, `sofar`, `urllib3`, `deepdiff`). SciPy уже даёт те же примитивы. Возможен опциональный независимый cross-check позже. Код не копировался. |
| **phonometry** | 4.0.1 / **MIT + EASA-ANP** | 258 записей в `tests/`, включая `metrology`, `signals`, `electroacoustics`; CI `python-app.yml` | Стандартизованные акустические методы; Python ≥3.12; зависимости NumPy/SciPy | **Не Stage 1.** Кандидат Stage 3 для A-weighting/психоакустики после проверки EASA-ANP-условий. Не подключать сейчас. |
| **Chirplab** | git main / **MIT** | Каталога `tests/` нет; CI только `build-win.yml` | Исходники `src/CLAnalysis.py`, `CLMeasurements/`, `CLGui/`; приложение для chirp-измерений | **Reference only.** Нет автотестов и библиотечного API для нашего ядра; возможен Stage 5 как ориентир по chirp. Код не копировался. |
| **Phonalyser** | git main / **AGPL-3.0** | `tests/` отсутствует (404); Java/Python-приложение | AGPL-3.0 | **Reference only.** Copyleft; в permissive/закрытое ядро код не включается. |
| **MeasureLab** | git main / **Unlicense (public domain)**; GitHub API показывает NOASSERTION | `tests/` из 4 Rust-файлов (`analysis_resilience`, `cepstrogram`, `launch_options`, `spectrogram_capacity`) | Rust/Python приложение (f64 после захвата, Rust-прототип), DSP-валидация не выделена в библиотеку | **Reference only.** Лицензия позволяет использовать, но это приложение, не проверенное DSP-ядро. |
| **Multitone Analyzer** | локальный `MultitoneSetup.exe` | исходников/лицензии/тестов нет | только бинарник | **Stage 4 comparative only**, не эталон и не зависимость. |

Дополнительно: лицензии NumPy/SciPy — BSD-3-Clause; pytest/pytest-cov — MIT.
Копирование кода кандидатов не выполнялось.

## 4. Последствия

- Минимальный runtime-след: два зрелых пакета; версии зафиксированы в
  `pyproject.toml`.
- Все DSP-функции возвращают/принимают float64; никакого GUI/аппаратного кода
  в `dsp/`, `signals/`, `measurements/`.
- Ошибки SciPy/SciPy-зависимостей не маскируются; входные параметры валидируются.
- Нет AGPL-кода; нет неизвестных лицензий.
- Проверка BH7 коэффициентов обязательна: неверный знак (обнаружен тестом)
  инвертирует окно. Это зафиксировано в тестах.

## 5. Открытые вопросы (требуют подтверждения)

1. Нужен ли позже **опциональный** pyfar cross-check в тестах (увеличит dev-зависимости)?
2. Для Stage 3: подключать ли `phonometry` для A-weighting или реализовать
   фильтр по IEC 61672 на SciPy (лицензия EASA-ANP требует отдельного решения)?
3. Reference-вектор Stage 1 сейчас считается в полной полосе Nyquist
   (кроме DC). Для Stage 3 базовая полоса 20 Гц–20 кГц задаётся параметром
   `band`; нужно ли уже сейчас фиксировать её как метрику по умолчанию?
4. Допуски стохастических метрик (SNR/шум) — 0.05 дБ в тестах; подтвердить
   как приёмочный уровень.

## 6. Источники

- pyfar: https://github.com/pyfar/pyfar, https://pypi.org/project/pyfar/0.8.1/
- phonometry: https://github.com/jmrplens/phonometry, https://pypi.org/project/phonometry/4.0.1/
- Chirplab: https://github.com/loudifier/chirplab
- Phonalyser: https://github.com/dgo42/Phonalyser
- MeasureLab: https://github.com/youtube-at-vach/MeasureLab
- SciPy/NumPy: https://scipy.org, https://numpy.org
