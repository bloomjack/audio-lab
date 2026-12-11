# 2026-12-11 — 96/32 подтверждён

- Стенд переведён на 96 кГц, 32 бита; профиль `allowed_sample_rates=(96000,)`.
- WDM-KS 1 кГц:
  - −1 dBFS: THD −106.38, THD+N −105.88, SNR 115.63 дБ;
  - −20 dBFS: THD −123.33, THD+N −98.48, SNR 98.81 дБ;
  - −60/−40 dBFS: THD −90.23/−93.46, SNR 60.61/79.59 дБ.
- Шум пола 20 Гц–20 кГц: −121.39 dBFS, A-weighted −123.50.
- АЧХ 20 Гц–40 кГц ровная: −21.25…−21.22 dBFS, ripple 0.035 дБ, −3 дБ нет.
- IMD CCIF −106.22, SMPTE −85.44; crosstalk −139.90 дБ.
- 44.1/48/96 подтверждены; 192 следующий.
- WASAPI для 96 не использовать; WDM-KS.
- WDM-KS Cosmos endpoint после re-enumeration иногда нужно переоткрыть.
- Тесты: **138 passed, 1 skipped**; документы: `docs/96k-validation.md`,
  обновлены stage2/stage3b/README/architecture.
