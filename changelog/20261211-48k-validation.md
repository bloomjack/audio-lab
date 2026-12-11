# 2026-12-11 — 48/32 подтверждён

- Стенд переведён на 48 кГц, 32 бита; профиль `allowed_sample_rates=(48000,)`.
- WDM-KS 1 кГц:
  - −1 dBFS: THD −106.37, THD+N −105.12, SNR 111.52 дБ;
  - −20 dBFS: THD −123.46, THD+N −94.92, SNR 95.24 дБ;
  - −60/−40 dBFS: THD −89.06/−93.74, SNR 60.56/79.64 дБ.
- Шум пола 20 Гц–20 кГц: −121.43 dBFS, A-weighted −123.59.
- АЧХ 20 Гц–20 кГц ровная: −21.26…−21.19 dBFS, ripple 0.068 дБ, −3 дБ нет.
- IMD CCIF −112.31, SMPTE −100.70; crosstalk −139.43 дБ.
- 44.1/32 остаётся подтверждённым исторически: THD+N −104.54, SNR 109.14.
- WASAPI 48 имеет НЧ-спад; для 48 использовать WDM-KS.
- WDM-KS Cosmos endpoint после re-enumeration иногда нужно переоткрыть.
- Тесты: **138 passed, 1 skipped**; документы: `docs/48k-validation.md`,
  обновлены stage2/stage3b/README/architecture.
