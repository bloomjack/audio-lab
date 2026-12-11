# 2026-12-11 — публикация проекта в GitHub

## Сделано

- Создан репозиторий `bloomjack/ADC_Cosmos`; позже переименован в `bloomjack/audio-lab` и открыт публично.
- Инициализирован Git, ветка `main`.
- Первый коммит `385909d`: исходники, тесты, `docs/`, `scripts/`, `changelog/`, малые JSON-результаты и golden PCM.
- Настроен remote `origin` и выполнен push в `main`.

## Что не вошло в Git

- `measurements/store/` — сырые захваты PCM (около 797 МБ).
- `Tweak_Cosmos/`, `MultitoneSetup/` — сторонние утилиты.
- PDF/MHTML/ZIP-справочники и крупные архивы — см. `.gitignore`.

## Проверка

- `git status`: рабочее дерево чистое, `main` отслеживает `origin/main`.
- GitHub API: репозиторий приватный, default branch `main`, HEAD `385909d`.
