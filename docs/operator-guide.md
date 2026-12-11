# Руководство оператора

Только действия и проверки. Статус проекта — в `README.md`, результаты — в
`docs/validation/`.

## 1. Область применения

Текущий стенд:

- DAC: TempoTec Sonata BHD Pro;
- ADC: E1DA Cosmos ADC PCM32/384;
- режим: **176.4 кГц, 32 бита, стерео**;
- транспорт: **WDM-KS**;
- профиль: `sonata-cosmos` (`COSMOS_ADC_4V5`), разрешён только 176400.

WASAPI не использовать для эталонных измерений: наш WASAPI-путь
нетранспарентен. Причины — `docs/decisions/ADR-002-audio-io.md`.

## 2. Перед измерением

1. Закрыть **Multitone Analyzer**, **Tweak Cosmos** и **REW**: они держат
   WDM-KS endpoint.
2. Проверить кабели: Sonata 4.4 мм → два XLR Cosmos, стерео L/R, без
   параллельного/моно-кабеля.
3. Проверить Cosmos: `2ch MODE`, диапазон **4.5 В**, 32 бита.
4. Убедиться, что уровень безопасен. Без `--allow-loud` не превышать
   −20 dBFS.
5. Проверить, что профиль `sonata-cosmos` и Fs 176400.

## 3. Установка и проверка ПО

```powershell
python -m pip install -e ".[test]"
python -m pytest -q
python -m pytest --cov=audio_lab --cov-report=term-missing -q
python -m audio_lab.cli selftest
```

Ожидаемо: **154 passed, 1 skipped**; `selftest` завершается без ошибок.
`wasapi.py` имеет низкое покрытие: потоковые ветки проверяются только с
железом.

## 4. Пробный прогон без железа

```powershell
python -m audio_lab.cli plan --profile sonata-cosmos --sample-rates 176400 `
  --json-out plan-176400.json
python -m audio_lab.cli run --scenario plan-176400.json `
  --backend mock --store measurements --allow-loud
```

Проверить: команда завершилась с кодом 0, в `measurements/` появились
JSON/PCM записи.

## 5. Реальный прогон 176.4/32

Использовать готовый сценарий:

```powershell
python -m audio_lab.cli run `
  --scenario measurements\scenario-176400-validation.json `
  --backend wdmks --allow-hardware `
  --store measurements\store `
  --run-label op-176400 `
  --duration 2.0 --settle 0.5 --play-tail 0.5
```

Перед запуском ещё раз: Multitone/Tweak/REW закрыты, кабель стерео, 2ch,
32 бита, 4.5 В.

## 6. Что проверить в результате

- `under/over/clipping = 0`;
- уровень близок к запросу;
- THD/THD+N/SNR соответствуют `docs/validation/176k-validation.md`;
- для 1 кГц −1 dBFS ориентир: THD+N ≈ −105.4 дБ, SNR ≈ 112 дБ;
- при −20 dBFS смотреть таблицу validation, не сравнивать с −1 dBFS.

Файлы: PCM, JSON и SQLite в `measurements/store/`. Повторный анализ возможен
из сохранённого PCM.

## 7. Типовые проблемы

| Симптом | Действие |
|---|---|
| WDM-KS `Invalid device` / endpoint пропал | Закрыть Multitone/Tweak/REW, перечислить устройства заново, искать Cosmos по имени. |
| Нет сигнала | Проверить кабель, `2ch MODE`, диапазон, выбранные input/output. |
| Каналы перепутаны | Проверить физический L/R; в профиле `channel_swap` должен соответствовать кабелю. |
| Высокий DC/«шум» около −59…−62 dBFS | Это внутренний offset Cosmos; для AC-измерений включать high-pass. |
| Уровень выше ожидаемого | Не использовать `--allow-loud` без проверки тракта; начать с −60 dBFS. |
| Результат хуже при WASAPI | Это ожидаемо; использовать WDM-KS. |

## 8. Ограничения

- IMD 88.2/176.4 не принят;
- абсолютная калибровка в вольтах **NOT_APPLICABLE**;
- round-trip latency **BLOCKED**;
- valid bits int32 **BLOCKED/DEFERRED**;
- методика **AES17-like**, не сертифицированный AES17;
- 160 кГц на 384 — ограничение тракта (−17.8 дБ), не полная полоса.
