# audio-lab — аудиоизмерительный комплекс

Python-комплекс для генерации тестовых сигналов, захвата через АЦП, измерений,
хранения сырых данных и воспроизводимых отчётов.

Текущий стенд: **TempoTec Sonata BHD Pro → E1DA Cosmos ADC PCM32/384**,
режим **176.4 кГц / 32 бита**, транспорт **WDM-KS**.

## Статус

- **Stage 1** — математическое ядро: реализовано и принято как основание.
- **Stage 2** — аудио-I/O: WDM-KS подтверждён на
  **44.1 / 48 / 88.2 / 96 / 176.4 / 192 / 384 кГц** по THD/THD+N/SNR/АЧХ.
  Текущий режим 176.4/32: THD+N −105.43 дБ, SNR 111.95 дБ,
  ripple 0.035 дБ, crosstalk −143.0 дБ.
  WASAPI для 44.1, НЧ-48 и 384 не использовать — см.
  `docs/decisions/ADR-002-audio-io.md`.
- **Stage 3A/3B** — измерительное ядро и аппаратный runner: реализованы.
- **Stage 3C** — инвентаризация, аудит THD+N, варианты AES17: выполнены.
- **Stage 3D (P0)** — Level/DC, H2–H20, DNR/linearity/ENOB, multitone,
  bandwidth: в работе. GUI/MCP не начаты.

Ограничения: IMD 88.2/176.4 не принят (−78 CCIF / −58 SMPTE); абсолютная
калибровка **NOT_APPLICABLE**; latency **BLOCKED**; valid bits
**BLOCKED/DEFERRED**; методика **AES17-like**, не сертифицированный AES17.

## Быстрый старт

```powershell
python -m pip install -e ".[test]"
python -m pytest -q
python -m audio_lab.cli selftest

python -m audio_lab.cli plan --profile sonata-cosmos --sample-rates 176400 `
  --json-out plan-176400.json
python -m audio_lab.cli run --scenario plan-176400.json `
  --backend mock --store measurements --allow-loud

# Реальный прогон: закрыть Multitone Analyzer, Tweak Cosmos и REW.
python -m audio_lab.cli run --scenario measurements\scenario-176400-validation.json `
  --backend wdmks --allow-hardware --store measurements\store `
  --run-label op-176400 --duration 2.0 --settle 0.5 --play-tail 0.5
```

Требования к реальному прогону: стерео-кабель L/R, `2ch MODE`, 32 бита,
Cosmos 4.5 В, безопасный уровень. Подробно — `docs/operator-guide.md`.

Тесты: **154 passed, 1 skipped** (hardware marker); покрытие ~78%.

## Документация

- `docs/README.md` — карта документации и правила ведения.
- `docs/operator-guide.md` — как безопасно выполнить измерение.
- `docs/validation/` — результаты по частотам, только условия и числа.
- `docs/decisions/` — ADR и выбор методик.
- `docs/reports/` — отчёты этапов: что сделано, тесты, ограничения.
- `docs/plans/` — планы этапов.
- `docs/reference/` — архитектура, формулы, численные ограничения,
  golden PCM, REW.
- `docs/agents/git-playbook.md` — памятка ИИ-агентам по Git.

## Структура

```text
src/audio_lab/
  audio_io/      # PCM, mock, WASAPI, WDM-KS, drift
  dsp/           # FFT, PSD, окна, fit, power, weighting
  signals/       # генерация и квантование
  measurements/  # THD/SNR, IMD, SFDR, crosstalk, noise, level, DNR, multitone
  experiments/   # профили, сценарии, runner
  storage/       # PCM/JSON/SQLite
  calibration/   # вольтовая калибровка
tests/           # unit + hardware-gated
scripts/         # вспомогательные проверки и golden PCM
```

## Репозиторий и данные

- GitHub: https://github.com/bloomjack/audio-lab (public).
- В Git входят исходники, тесты, docs, scripts, changelog и малые
  JSON/эталонные PCM.
- Не входят: `measurements/store/` (сырые захваты), `Tweak_Cosmos/`,
  `MultitoneSetup/`, PDF/MHTML/ZIP-справочники — см. `.gitignore`.
- Большие данные хранить отдельно; при необходимости подключить Git LFS.
