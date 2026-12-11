# Проверка тракта через REW (2026-12-11)

## 1. Коннектор

Найден готовый MCP-коннектор:

- `C:\Users\HOME\.config\kilo\mcp\rew-mcp-server`
- REW API: **608 operations**, live.
- REW: `C:\Program Files\REW\roomeqwizard.exe`, версия **5.40 Beta 155**.
- API-порт: `127.0.0.1:4735`.

Запуск REW с API:

```powershell
& "C:\Program Files\REW\roomeqwizard.exe" -api
```

После запуска `rew_status` = connected, `api_info.version = 0.9.9`.

## 2. Настройки REW

- Драйвер: Java.
- Fs: **176400 Hz**.
- Output: `EXCL: ЦАП USB (Sonata BHD Pro)`, channel `L`.
- Input: `EXCL: Лин. вход (E1DA Cosmos ADC PCM32/384)`, channel `1`.
- `treat32Bitas24Bit = true`.
- RTA: Spectrum, FFT **256k**, window **Blackman-Harris 7**, averaging 4,
  distortion enabled, AES17 notch enabled, band 20 Гц–20 кГц.
- Generator: sine, 1 кГц, **−20 dBFS**.

## 3. Результат RTA

Generator был запущен, RTA отработала 4 усреднения, затем оба остановлены.

| Параметр | Значение |
|---|---:|
| Fundamental | −21.21 dBFS |
| THD | **−101.63 дБ** |
| THD+N | **−81.38 дБ** |
| SNR | **81.44 дБ** |
| ENOB | 16.75 |
| Higher harmonic distortion | −103.80 дБ |
| Clock drift | +7.50 ppm |
| Peak level | −21.13 dBFS |

Тракт подтверждён: сигнал 1 кГц доходит от Sonata до Cosmos, уровень
соответствует генератору, RTA видит гармоники и шум.

## 4. Сравнение с нашим 176.4/32 WDM-KS

Наш WDM-KS при −20 dBFS, 1 кГц:

- THD −115.50 дБ;
- THD+N −93.26 дБ;
- SNR 93.54 дБ.

REW RTA показывает более высокий THD+N/шум. Это **не противоречие**:
RTA-методика/окно/notch и Java-путь отличаются от WDM-KS + refine-f0 +
AES17-like notch. Для сертификации нужен одинаковый метод и одинаковый PCM;
REW RTA здесь — независимая проверка наличия/уровня/грубых искажений.

## 5. Ограничения

- **REW не Pro.** Автоматический sweep через API возвращает HTTP 401:
  `A Pro upgrade license is required for this action`. Поэтому sweep-
  измерения через REW API недоступны; использована RTA.
- SPL-значения RTA не откалиброваны; используйте dBFS/относительные единицы.
- REW Java-путь не равен WDM-KS; перед нашими WDM-KS-прогонами REW нужно
  закрывать, иначе endpoint может быть занят.
- REW `treat32Bitas24Bit=true`; учитывать при сравнении.

## 6. Вывод

REW-коннектор работает, тракт на 176.4/32 через REW проверен. Для полного
REW sweep нужен Pro; текущая RTA-проверка подтверждает работоспособность
тракта, но не заменяет наш WDM-KS/AES17-like анализ.


## 7. Почему без сигнала видно около −59 dB

Нулевой выход, 176.4/32, WDM-KS, захват 2 с:

- среднее (DC): **0.000746** → **−62.5 dBFS**;
- peak: **−61.96 dBFS**;
- шум 20 Гц–20 кГц (DC исключён): **−118.9 dBFS RMS**.

То есть на входе присутствует **постоянный DC offset**, а не сигнал и не
шумовой пол. REW показывает его как уровень около −59…−62 dBFS. При
включённом REW input high-pass peak падает примерно до **−88.6 dBFS**.
Проверка с **отключёнными входами Cosmos**: DC остался **0.000749**
(−62.5 dBFS), шум 20 Гц–20 кГц −119.1 dBFS. Значит, offset находится
**внутри Cosmos ADC**, а не в Sonata/кабеле/земле. Это не сигнал и не
шумовой пол; для AC-измерений использовать high-pass/AC и учитывать DC
отдельно.
Для AC-измерений включать high-pass или явно измерять DC отдельно.


## 8. Ограничение REW по 384 кГц

`/audio/samplerates` REW 5.40 Beta 155 возвращает только
44.1/48/88.2/96/176.4/192 кГц. **384 кГц через REW API не поддерживается**.
Поэтому 384/32 проверялся нашим `audio-lab` через WDM-KS, а не REW.
REW-кросс-проверка есть только для 176.4/32 (RTA).
