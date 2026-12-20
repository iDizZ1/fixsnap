# Доставка на закрытый staging

## Границы

FakeOtpProvider не доставляет код и не даёт выполнить вход через API. Android -
демо-приложение; APK, подключённый к staging, не публикуется. Подключение URL,
mTLS и авторизованный сценарий Android, настоящие OTP и полный
MOVE_IN → PDF → MOVE_OUT (включая роли) - вне рамок документа.

## CI

| Workflow | Что делает |
|---|---|
| `Container checks` (PR/push в master) | Сборка backend-образа, изолированный smoke, Trivy, CycloneDX SBOM как артефакт CI. |
| `Backend checks` | PostgreSQL 16, миграции, Ruff, compileall, pytest `--require-postgres` - без изменений. |
| `Android CI` (master и PR) | lint, unit, инструментальные тесты, debug APK. |

Порог Trivy - исправимые CRITICAL (временный, согласовать с командой). Обычный
CI не отправляет сообщения, не получает staging secrets и не выкладывает образ.
Побайтовая воспроизводимость сборки не гарантируется (теги базовых образов и
диапазоны Python-зависимостей). На стенд передаётся digest SHA-256; тег `latest`
не используется.

## Настройка GitHub (вручную)

1. **Branch protection / rulesets** на `master`: ревью и checks `Backend checks`,
   `Lint`, `Tests`, `Instrumented Tests on emulator`, `Build debug APK`,
   `Container build and scan`. Защитить workflows, инфраструктурные скрипты,
   Environment и GitHub Actions от изменений без ревью. Форкам staging secrets
   не выдавать.
2. **Environment `staging`**: разрешить только `master`, включить required
   reviewers. Файлы workflow этого не создают. Если required reviewers
   недоступны на тарифе - автоматическую выкладку не использовать.
3. **GHCR**: `packages:write` только в job `publish`, `packages:read` - у
   staging runner. Логин через краткоживущий `GITHUB_TOKEN` во временном
   `DOCKER_CONFIG`.
4. **Self-hosted runner** с метками `self-hosted`, `linux`, `fixsnap-staging`.
   Не назначать ему `pull_request` и недоверенные репозитории. Доступ к Docker
   и локальным ключам = административный доступ к стенду. Защитить runner
   group, хост и workspace; использовать изолированный staging, не production.
5. **Variables Environment**: `STAGING_HEALTH_URL` (HTTPS,
   `https://host:443/api/v1/ready`); `STAGING_CA_FILE`,
   `STAGING_CLIENT_CERT_FILE`, `STAGING_CLIENT_KEY_FILE` - абсолютные пути на
   runner, не содержимое секретов. TLS-ключи и `staging.env` - только на хосте
   с ограниченными правами, не в репозитории и не в артефактах.
6. **Хост**: `/opt/fixsnap/staging.env` по `staging.md`; `STAGING_TLS_DIR` -
   абсолютный путь. БД `fixsnap_staging`; тестовая - отдельно. Установлены
   Docker Compose, Python 3, curl, flock. Runner имеет доступ к registry и
   HTTPS через mTLS.

Compose project name - `fixsnap-staging`. Перед первой выкладкой убедиться, что
это нужный staging и данные сохранены. Старые compose-файлы из рабочего каталога
не используются: релиз копируется в `/opt/fixsnap/releases/<SHA>`.

## Ручная выкладка

Actions → Staging delivery → Run workflow → `master` → ввести `verified` только
после фактической проверки резервных копий БД и storage (это заявление
оператора, не автоматический тест восстановления). Пройти утверждение в
Environment. Workflow проверяет: выбранная ревизия - вершина `master`;
последние push-запуски трёх workflow для SHA успешны, включая обязательные
jobs. Пока проверка выполняется - ждать и запускать delivery заново.

`publish` собирает и сканирует образ, пушит в GHCR, передаёт digest на runner.
`host lock` + GitHub concurrency исключают параллельный deploy на одном хосте;
для нескольких серверов блокировку обеспечивать отдельно. Перед миграцией
останавливаются старые API и worker; миграция выполняется один раз под
advisory lock; контейнеры пересоздаются с новым digest. Backup обязателен для
каждой выкладки. После старта проверяются HTTPS/mTLS readiness и health всех
worker.

Это не авторизованный бизнес-smoke и не проверка содержимого PDF. Fake OTP не
раскрывается; фиктивного «успешного» E2E нет. Полноценный smoke - после
появления реальных OTP и авторизованного сценария Android.

## Откат и метаданные

| Ситуация | Действие |
|---|---|
| Миграция завершилась, схема совместима | Оператор вручную возвращает предыдущий digest. |
| Совместимость неизвестна | forward-fix или согласованное восстановление обеих копий. |
| Автоматический downgrade БД | Не выполняется. |

До начала deploy записать `/opt/fixsnap/state/release` и
`/opt/fixsnap/state/image`. После успеха они обновляются; историей релизов не
являются. При сбое старые процессы могут остаться остановленными, а схема -
обновлённой: проверить миграцию и состояние БД до повтора. Для повтора того же
SHA после диагностики перенести `/opt/fixsnap/releases/<SHA>` вручную. Volumes
не удалять, `docker compose down -v` не вызывать.

Пример возврата предыдущего **совместимого** образа:

```bash
# OLD_SHA и OLD_IMAGE взять из сохранённых перед обновлением метаданных.
export FIXSNAP_IMAGE="$OLD_IMAGE"
cd "/opt/fixsnap/releases/$OLD_SHA"
docker compose -p fixsnap-staging --env-file /opt/fixsnap/staging.env \
  -f compose.staging.yaml --profile notification-stub \
  up -d --no-build --no-deps --force-recreate \
  api documents notifications media-cleanup document-cleanup invitations auth-cleanup checkout-reminders proxy
```

Перед возвратом убедиться, что образ с digest доступен локально или в GHCR;
после - проверить readiness и worker. При несовместимой схеме старый образ без
согласованного плана восстановления не запускать.

## Проверки

```bash
cd backend
python -m ruff check .
python -m compileall -q app tests alembic
python -m pytest -q -W error --strict-markers --require-postgres
bash ops/scripts/smoke-staging.sh --confirm-disposable
```

TEST_DATABASE_URL задать в отдельной тестовой PostgreSQL согласно README.
Для каждого реального запуска фиксировать: SHA исходников, digest образа,
CI runs, результаты backup/migration/readiness, время и статус
PASS/FAIL/NOT RUN - без секретов. Deploy, restore, live OTP, загрузку PDF,
Android E2E и branch protection не считать проверенными до фактического
выполнения в GitHub/на хосте.