# Отчёт Stage 3B — аппаратный runner

**Дата:** 2026-12-11. **Статус:** runner реализован; mock и реальный WDM-KS
проверены. Детальные результаты — в `docs/validation/`.

## 1. Реализовано

- `experiments/runner.py`: `RunnerConfig`, `DacMeasurementRunner.run`,
  генерация сигналов, анализ Stage 3A, запись каждого захвата в
  `MeasurementStore`.
- `MockBackend.loopback`: bit-exact play → capture без железа.
- CLI `audio-lab run`:
  - `--backend mock` — безопасный прогон;
  - `--backend wasapi|wdmks` — только с `--allow-hardware`;
  - `--scenario`, `--store`, `--run-label`, `--duration`, `--settle`,
    `--play-tail`, `--allow-loud`.

## 2. Проверка

```powershell
python -m pytest -q
python -m pytest --cov=audio_lab --cov-report=term-missing -q
```

- **154 passed, 1 skipped** (hardware marker); покрытие ~78%.
- Mock end-to-end: PCM/JSON/SQLite записаны, summary читается обратно,
  команда завершается с кодом 0.
- WASAPI/WDM-KS без `--allow-hardware` возвращают структурированную ошибку
  и код 2.

## 3. Результаты по Fs

WDM-KS, 1 кГц, −1 dBFS:

| Fs | THD+N | SNR | Validation |
|---:|---:|---:|---|
| 44.1 | −104.54 дБ | 109.14 дБ | `docs/validation/44k1-validation.md` |
| 48 | −105.12 дБ | 111.52 дБ | `docs/validation/48k-validation.md` |
| 88.2 | −105.46 дБ | 112.21 дБ | `docs/validation/88k-validation.md` |
| 96 | −105.88 дБ | 115.63 дБ | `docs/validation/96k-validation.md` |
| 176.4 | −105.43 дБ | 111.95 дБ | `docs/validation/176k-validation.md` |
| 192 | −105.88 дБ | 115.63 дБ | `docs/validation/192k-validation.md` |
| 384 | −105.90 дБ | 115.26 дБ | `docs/validation/384k-validation.md` |

IMD 88.2/176.4 не принят; для остальных Fs результаты и ограничения — в
соответствующих validation-файлах.

## 4. Ограничения

1. WASAPI 44.1 / НЧ-48 / 384 не приняты; для метрологии — WDM-KS.
2. Runner не выполняет абсолютную калибровку: результаты относительные.
3. Нет resume/очереди и GUI.
4. Текущий профиль `sonata-cosmos` разрешает только 176400.
5. `valid bits` int32 не сертифицированы; latency BLOCKED.

## 5. Следующий шаг

- Закрыть P0-пробелы Stage 3D: alias-флаги, crest-optimization,
  CLI-подкоманды.
- P1: jitter/time response, расширенные sweep.
- GUI — после стабилизации runner и хранения.
