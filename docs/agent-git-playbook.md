# Памятка ИИ-агенту: создание и публикация проекта в Git

Версия: 2026-12-11. Область: GitHub/Git, Windows, проекты с кодом, документацией и результатами измерений.

## 1. Главные правила

1. **Не отправлять пароли, PAT и приватные ключи в чат.** Аутентификация — через Git Credential Manager, SSH-ключ или уже настроенный токен.
2. **Приватность по умолчанию.** Новый репозиторий создавать `private`, если пользователь явно не сказал `public`.
3. **Публикация — отдельное решение.** Перед `public` проверить лицензию, секреты, персональные данные, внутренние документы и чужие файлы.
4. **Не делать `git add .` вслепую.** Сначала `.gitignore`, затем `git status`, затем проверка размера и секретов.
5. **Не переписывать историю и не делать force-push без явного разрешения.** Если секрет уже попал в публичную историю — считать его скомпрометированным и ротировать.

## 2. Preflight

Перед созданием репозитория агент обязан выяснить:

- полный путь проекта и его корень;
- есть ли уже `.git` и remote;
- имя владельца/организации и желаемое имя репозитория;
- видимость: `private` или `public`;
- лицензию: MIT, Apache-2.0, proprietary или «пока без лицензии»;
- что делать с большими данными: исключить, Git LFS или внешнее хранилище;
- кто и как аутентифицируется: GCM, SSH или PAT.

Проверки:

```powershell
git --version
git status --short --branch
git remote -v
git config --global --list --show-origin
```

Если проект ещё не Git-репозиторий, `git status` вернёт `not a git repository` — это нормально.

## 3. Аутентификация

### Предпочтительный путь

- Установлен GitHub CLI: `gh auth login`, затем `gh repo create`.
- Или SSH: ключ добавлен в GitHub как **Authentication key**, проверка `ssh -T git@github.com`.
- Или HTTPS + Git Credential Manager: пароль/PAT вводится один раз в GUI, в чат не попадает.

### Проверка GitHub API без вывода токена

В Windows с Git Credential Manager можно получить уже сохранённый токен, не печатая его:

```powershell
$cred = @("protocol=https`nhost=github.com`n`n" | git credential fill 2>&1)
$passLine = $cred | Where-Object { $_ -like 'password=*' } | Select-Object -First 1
if (-not $passLine) { throw 'Нет сохранённого GitHub credential' }
$token = $passLine.Substring(9)
$h = @{
    Authorization = "Bearer $token"
    'User-Agent'  = 'ai-agent'
    Accept        = 'application/vnd.github+json'
}
```

Правила:

- не выводить `$token` в лог, ответ или сообщение;
- не передавать токен аргументом командной строки;
- не сохранять токен в файлы проекта;
- при ошибке 401/403 не повторять вслепую — проверить scopes и срок действия.

## 4. Создание репозитория

### Вариант A: GitHub CLI

```powershell
gh repo create <owner>/<repo> --private --source=. --remote=origin --push
```

Для публичного:

```powershell
gh repo create <owner>/<repo> --public --source=. --remote=origin --push
```

### Вариант B: GitHub API

Сначала проверить, что имя свободно:

```powershell
Invoke-RestMethod -Headers $h -Uri 'https://api.github.com/repos/<owner>/<repo>'
```

`404` обычно означает, что имя свободно. Затем создать:

```powershell
$body = @{
    name        = '<repo>'
    description = '<краткое описание>'
    private     = $true
    auto_init   = $false
} | ConvertTo-Json

Invoke-RestMethod -Method Post -Headers $h `
    -Uri 'https://api.github.com/user/repos' `
    -Body $body -ContentType 'application/json'
```

Для организации:

```text
POST https://api.github.com/orgs/<org>/repos
```

Не создавать пустой репозиторий с `auto_init=true`, если затем нужен первый коммит из локального проекта: это создаст лишний merge.

## 5. Подготовка проекта

### `.gitignore`

Исключать:

- виртуальные окружения, кэши, coverage;
- сырые захваты и большие бинарные данные;
- сторонние утилиты и архивы;
- PDF/MHTML/ZIP-справочники, если они не являются частью проекта;
- локальные конфиги и секреты.

Пример:

```gitignore
__pycache__/
*.py[cod]
.pytest_cache/
.coverage
htmlcov/
build/
dist/
*.egg-info/
.venv/

measurements/store/
*.pcm32
*.wav

Tweak_Cosmos/
MultitoneSetup/
*.pdf
*.zip
*.mhtml

.env
.env.*
*.key
```

Важно: шаблоны должны быть **узкими**. Нельзя исключать все `*.json` или все `*.pcm32`, если часть из них — эталонные данные, которые нужны в репозитории.

### `.gitattributes`

Для предсказуемых переводов строк и бинарных файлов:

```gitattributes
* text=auto

*.pcm32 binary
*.wav binary
*.png binary
*.jpg binary
```

### README

В README должны быть:

- что это за проект;
- текущий статус;
- как установить и запустить;
- как прогнать тесты;
- что не входит в Git и где лежат большие данные;
- ссылка на репозиторий;
- статус лицензии.

### Лицензия

- `public` без `LICENSE` = «все права сохранены»; это не open source.
- Если проект должен быть открытым для использования, согласовать MIT/Apache-2.0.
- Не добавлять лицензию «по умолчанию» без решения владельца.

## 6. Большие файлы и данные

Проверить размеры до коммита:

```powershell
Get-ChildItem -Recurse -File | Sort-Object Length -Descending |
    Select-Object -First 20 FullName, Length
```

Проверить staged-файлы:

```powershell
$files = git diff --cached --name-only
$rows = foreach ($f in $files) {
    $p = Join-Path (Get-Location) $f
    if (Test-Path -LiteralPath $p -PathType Leaf) {
        [pscustomobject]@{ Path = $f; Bytes = (Get-Item -LiteralPath $p).Length }
    }
}
$rows | Sort-Object Bytes -Descending | Select-Object -First 15
($rows | Measure-Object Bytes -Sum).Sum
```

Правила:

- GitHub отклоняет файлы >100 МБ; большие репозитории деградируют;
- Git LFS — только после согласования, потому что LFS меняет процесс клонирования;
- сырые измерения обычно лучше хранить вне Git;
- эталонные небольшие файлы (golden) можно хранить в Git, если это осознанное решение.

## 7. Секреты

Быстрая проверка staged-файлов:

```powershell
git grep --cached -n -I -E "(ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|BEGIN (OPENSSH|RSA|EC) PRIVATE KEY|password[[:space:]]*=[[:space:]]*[^[:space:]]+)"
```

Это не заменяет полноценный сканер. Если есть `gitleaks`/`trufflehog`, использовать их.

Если секрет найден:

1. не коммитить;
2. удалить из рабочей копии и из staged;
3. если уже закоммичен — ротировать секрет;
4. историю чистить только по явному разрешению (`git filter-repo`/BFG), затем force-push;
5. для публичного репозитория считать секрет утёкшим сразу.

## 8. Первый коммит и push

```powershell
git init -b main
git add .
git status --short
git diff --cached --stat
git commit -m "Initial import: <краткое описание>"
git remote add origin https://github.com/<owner>/<repo>.git
git push -u origin main
```

Если remote уже есть:

```powershell
git remote set-url origin https://github.com/<owner>/<repo>.git
git push -u origin main
```

Правила:

- не коммитить сгенерированные файлы, если они не нужны;
- не добавлять `node_modules`, `.venv`, `dist`, `build`;
- сообщение коммита — по смыслу изменения, без «update»;
- после push проверить, что ветка отслеживает `origin/main`.

## 9. Проверка результата

```powershell
git status --short --branch
git log --oneline -3
git ls-remote --heads origin
```

Ожидаемо:

- `## main...origin/main`;
- локальный HEAD совпадает с remote;
- нет незакоммиченных изменений;
- в GitHub репозиторий имеет нужную видимость и default branch.

Проверка через API:

```powershell
$r = Invoke-RestMethod -Headers $h -Uri 'https://api.github.com/repos/<owner>/<repo>'
"$($r.full_name) private=$($r.private) default=$($r.default_branch)"
```

## 10. Переименование и смена видимости

Переименование через API:

```powershell
$body = @{
    name       = '<new-name>'
    private    = $false
    visibility = 'public'
} | ConvertTo-Json

Invoke-RestMethod -Method Patch -Headers $h `
    -Uri 'https://api.github.com/repos/<owner>/<old-name>' `
    -Body $body -ContentType 'application/json'
```

После переименования:

```powershell
git remote set-url origin https://github.com/<owner>/<new-name>.git
```

Обновить:

- README и ссылки в docs;
- changelog;
- CI-бейджи и clone-команды;
- локальную папку проекта, если это возможно.

GitHub обычно оставляет redirect со старого URL, но полагаться на него нельзя. Локальная папка может не переименоваться, если её держит терминал, IDE или Explorer; не форсировать, а сообщить владельцу.

## 11. Публичный репозиторий: дополнительные проверки

Перед `public`:

- нет секретов, токенов, приватных ключей;
- нет персональных данных и внутренних путей, если они не нужны;
- нет чужих PDF/архивов с неясной лицензией;
- `AGENTS.md` и внутренние документы можно публиковать;
- лицензия согласована;
- включены secret scanning и branch protection, если доступно;
- CI не печатает секреты и не запускает недоверенный код с правами записи.

Не переключать `private → public` без явного сообщения пользователя.

## 12. Claude-бот в репозитории

`claude[bot]` или «Claude» в contributors — обычно GitHub App/Action Anthropic, а не человек.

Зачем добавляют:

- автоматический review PR;
- реализация небольших issue;
- исправление CI;
- обновление документации;
- ответы на `@claude` в issue/PR.

Риски:

- расход API-токенов/денег;
- нужны права записи;
- prompt injection через issue/PR;
- ошибки и лишние изменения;
- публичный репозиторий повышает риск злоупотребления.

Если подключать:

- только по решению владельца;
- минимальные permissions;
- `pull_request`, а не опасный `pull_request_target` без аудита;
- branch protection и обязательный human review;
- секрет `ANTHROPIC_API_KEY` только в GitHub Secrets;
- не давать боту доступ к production-секретам.

## 13. Windows-особенности

- Git может писать `LF will be replaced by CRLF` — это нормально при `core.autocrlf=true`; для единообразия использовать `.gitattributes`.
- PowerShell 5.1 читает файлы в ANSI; для UTF-8 документов использовать инструменты, которые явно работают с UTF-8, или Python.
- Не использовать `cd` внутри команд, если инструмент поддерживает `workdir`.
- Переименование папки может быть заблокировано открытым терминалом/IDE/Explorer; закрыть процессы или оставить папку как есть.
- Не хранить токены в PowerShell history; использовать GCM/SSH.

## 14. Definition of Done

- [ ] Репозиторий создан с согласованной видимостью.
- [ ] `.gitignore` и `.gitattributes` проверены.
- [ ] Большие файлы и сторонние архивы исключены.
- [ ] Секреты не попали в staged.
- [ ] README описывает запуск, тесты, данные и лицензию.
- [ ] Первый коммит создан, push выполнен.
- [ ] `git status` чистый, `main` отслеживает `origin/main`.
- [ ] GitHub API подтверждает имя, видимость и default branch.
- [ ] Изменение зафиксировано в changelog.
- [ ] При публикации проверены лицензия, внутренние документы и secret scanning.

## 15. Антипаттерны

- `git add .` без `.gitignore` и проверки размеров.
- Публикация репозитория с токеном в истории.
- Коммит `measurements/store`, `node_modules`, `.venv`, `dist`.
- Переименование репозитория без обновления remote и README.
- Force-push «чтобы почистить историю» без разрешения.
- Добавление Claude-бота с правами `write` на весь репозиторий без branch protection.
- Публичный репозиторий без лицензии, когда пользователь ожидал open source.
