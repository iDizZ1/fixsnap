# FixSnap — backend

Серверная часть FixSnap на FastAPI и PostgreSQL.

## Стек

Python 3.12+, FastAPI, Uvicorn, PostgreSQL 16, SQLAlchemy 2.0 (sync),
psycopg 3, Alembic, Pydantic Settings, pytest и Ruff.
Backend разделён на модули, но работает как одно приложение.
Версии зависимостей — в `pyproject.toml`, lock-файла пока нет.

## Локальный запуск

Нужны Python 3.12+ и Docker Compose. Команды запускаем из `backend/`.

Windows (PowerShell):

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
Copy-Item .env.example .env
docker compose up -d --wait db
python -m alembic upgrade head
python -m uvicorn app.main:app --reload
```

Linux / macOS:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
cp .env.example .env
docker compose up -d --wait db
python -m alembic upgrade head
python -m uvicorn app.main:app --reload
```

Если PostgreSQL уже запущен, Docker не нужен. Достаточно указать
`DATABASE_URL` в `.env` (драйвер `postgresql+psycopg`).
Если порт 5432 занят, меняем `POSTGRES_PORT` и порт в `DATABASE_URL`.
Имя БД, пользователь и пароль в настройках PostgreSQL и URL должны совпадать.
Спецсимволы в пароле для URL нужно закодировать (percent-encoding).
Если `.env` уже есть, повторно копировать пример не нужно.

`.env.example` — настройки для локальной разработки. Порт БД доступен только
на localhost. Реальные пароли не коммитим; на стенде передаём `DATABASE_URL`
через секреты окружения.

## Закрытый staging (9.4)

Для развёртывания через отдельный Docker Compose, Nginx с TLS и mTLS,
контролируемую миграцию и фоновые процессы используйте
[инструкцию staging](../docs/operations/staging.md).
Текущий production-режим с FakeOtpProvider разрешён только явно и только
для закрытого стенда с синтетическими данными, до этапа 9.1.

## CI/CD staging (9.5)

Проверки, создание образа, защищённый ручной deploy и откат описаны в
[инструкции доставки](../docs/operations/staging-delivery.md).

## Уведомления

После миграции авторизованные участники договора получают карточки во входящих.
API под `/api/v1/notifications` поддерживает список (`GET /`, параметры
`limit`, `offset`), счётчик (`GET /unread-count`) и отметку прочтения
(`POST /{id}/read`, `POST /read-all`).

Для локальной проверки фоновой доставки задайте в `.env`
`NOTIFICATIONS_STUB_ENABLED=true` и `AUTH_ENV=development` или `test`.
На закрытом стенде production также нужен явный флаг
`AUTH_ALLOW_FAKE_OTP_IN_PRODUCTION=true`; STUB не отправляет сообщения.
Перезапустите API и создайте новое событие, например отправьте опись на проверку.
Из `backend/` запустите:

```powershell
python -m app.scripts.notification_worker --stub --once --limit 20
python -m app.scripts.notifications remind-checkout
python -m app.scripts.notifications retry <delivery-id>
```

`--poll` обрабатывает очередь непрерывно. Состояние `SIMULATED` означает
локальное завершение без отправки. Повтор принимает ID задачи `FAILED` из
`notification_deliveries` и сохраняет исходную карточку. Команда напоминаний
работает и при выключенном stub. Запускайте её регулярно, чтобы захватить
трёхдневное окно до выезда по часовому поясу квартиры.

Перед включением примените `0011_notifications` через `python -m alembic upgrade head`.
Для отката приложения остановите worker и команду напоминаний, затем верните
предыдущую версию приложения с сохранением таблиц. Откат самой миграции
удаляет карточки и историю локальной доставки.

## Фоновые процессы

Основная команда для надзора работает из установленного пакета.
`--once` выполняет одну пачку, `--poll` обрабатывает очередь непрерывно,
`--stats` возвращает текущие счётчики без изменений БД. Предел пачки
задаётся через `--limit` (по умолчанию 20), отдельный дедлайн через
`--timeout` (по умолчанию 600 секунд), пауза через `--interval`.

| Задача | Имя для `app.scripts.background_workers` | Пауза по умолчанию |
| --- | --- | --- |
| Рендер и восстановление очереди PDF | `documents` | 2 с |
| Локальная имитация доставки | `notifications --stub` | 2 с |
| Очистка журнала и объектов Media | `media-cleanup` | 60 с |
| Закрытие подтверждённых отказов записи PDF | `document-cleanup` | 300 с |
| Истечение приглашений и очистка их счётчиков | `invitations` | 60 с |
| Очистка просроченных login challenge, сессий и счётчиков Auth | `auth-cleanup` | 300 с |
| Напоминания о выезде по часовому поясу квартиры | `checkout-reminders` | 300 с между обходами |

Запуск из PowerShell или Linux с активным окружением:

```text
python -m app.scripts.background_workers documents --poll
python -m app.scripts.background_workers media-cleanup --once --limit 20
python -m app.scripts.background_workers invitations --stats
```

Для уведомлений дополнительно укажите `--stub` и параметры локального
stub из раздела «Уведомления». Для разовой диагностики Media используйте
`python -m app.scripts.cleanup_media --dry-run`. Для PDF доступны
`python -m app.scripts.documents stats` и
`python -m app.scripts.documents cleanup --dry-run`. Полный ручной обход
напоминаний запускайте через `python -m app.scripts.notifications remind-checkout`.

### Надзор на Linux

Установите тот же пакет и версию, что у API, в `/opt/fixsnap/venv`.
Настройте системного пользователя `fixsnap`, миграции и файл
`/etc/fixsnap/backend.env` с теми же БД и общим приватным хранилищем,
которые использует API. Для локального хранилища задайте абсолютный путь
`STORAGE_LOCAL_ROOT` за пределами временных каталогов. Установите шаблон
из `ops/systemd/fixsnap-worker@.service` в `/etc/systemd/system/`.

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now fixsnap-worker@{documents,media-cleanup,document-cleanup,invitations,auth-cleanup,checkout-reminders}.service
journalctl -u fixsnap-worker@documents.service -f
```

В dev/test при необходимости установите отдельный drop-in
`ops/systemd/fixsnap-worker@notifications.service.d/stub.conf`, включите
локальный stub в окружении, перечитайте unit-файлы и запустите
`fixsnap-worker@notifications.service`. Для ручной проверки на Windows
используйте `--once`, а для длительного запуска используйте `--poll` под
доступным системным диспетчером процессов.

### Диагностика и восстановление

- Журнал содержит `worker_batch` со счётчиками `metrics`, количеством
  ошибок `errors` и временем `last_success_at`. Следите за ростом
  `backlog`, `due`, `failed` и `expired_leases`, а также за повторяющимися
  `worker_error`. Для напоминаний отчёт показывает объём обхода
  `active_contracts`, поскольку до записи события отдельной очереди нет.
- Для `--once` и `--stats` код 0 означает успешное выполнение,
  код 1 — ошибку пачки или операций в ней, код 2 — ошибку параметров.
  При сбое БД `--poll` ждёт интервал и пробует снова. Транзакции
  worker ограничены таймаутами PostgreSQL на запрос и ожидание блокировки.
- При SIGINT/SIGTERM надзор перестаёт брать новые пачки и даёт текущей
  до 20 секунд на завершение. Если дедлайн исчерпан, дочерний процесс
  останавливается. Перезапустите unit обычным `systemctl restart`.
  Media, PDF и уведомления подбирают задачи после истечения lease.
  Повтор обхода напоминаний использует тот же ключ для договора и локальной даты.
- При проблемах со storage проверьте доступ тем же пользователем, что запускает
  API и worker. Очистка Media сверяет ссылки и исход записи. Очистка Documents
  закрывает записи с подтверждённым отказом, сохраняя READY и неподтверждённые
  объекты. Решения об удалении при неизвестном исходе требуют сверки журнала.

## Проверка

- Swagger: http://127.0.0.1:8000/docs
- OpenAPI: http://127.0.0.1:8000/openapi.json
- GET http://127.0.0.1:8000/api/v1/health — работает ли API.
- GET http://127.0.0.1:8000/api/v1/ready — доступна ли БД (`SELECT 1`).
  При ошибке подключения через SQLAlchemy возвращаем 503. Этот маршрут не проверяет миграции.

Тесты и линтер (в отдельном терминале с активным `.venv`):

```bash
python -m pytest -q
python -m ruff check .
```

Health/readiness, схему ORM и SQL миграции проверяем без подключения к БД.
Для интеграционных тестов запускаем отдельный PostgreSQL.

Остановить PostgreSQL:

```bash
docker compose down
```

Данные остаются в Docker volume. Флаг `-v` удалит volume вместе с данными.

## Структура

- `app/main.py` — создание приложения FastAPI.
- `app/core/config.py` — настройки из окружения и `.env`.
- `app/db/base.py` — базовый класс ORM и имена ограничений.
- `app/db/mixins.py`, `app/db/types.py` — общие поля и перечисления.
- `app/db/session.py` — создание Engine по необходимости и сессия на запрос.
- `app/db/models.py` — импорт моделей для Alembic.
- `app/api/` — роутер `/api/v1`, health и readiness.
- `app/modules/` — auth, users, properties, contracts, inventory, invitations.
- `alembic/` — миграции БД.
- `tests/` — тесты API, моделей, миграций и ограничений PostgreSQL.
- `app/scripts/seed_demo.py` — демо для локальной БД.
- `compose.yaml` — PostgreSQL для разработки и тестов. API запускаем вне Docker.

В каждом модуле `models.py` описывает таблицы, `schemas.py` — данные API,
`service.py` — бизнес-логику и транзакции, `router.py` — HTTP-маршруты.
Роутеры авторизации и профиля обслуживают запросы через `/api/v1`.
Репозитории добавим, когда понадобятся.

## База данных

Роль пользователя зависит от договора, не от аккаунта.
У нового договора квартиры отдельная опись: предыдущая аренда не меняется.

| Таблица | Что хранит |
| --- | --- |
| `users` | Аккаунт и подтверждённый телефон |
| `properties` | Квартира и управляющий |
| `contracts` | Условия аренды |
| `contract_participants` | Участники и их роли |
| `inventories` | Исходная опись договора |
| `inventory_rooms` | Комнаты описи |
| `inventory_items` | Предметы и их состояние |

```mermaid
erDiagram
    users ||--o{ properties : manages
    properties ||--o{ contracts : contains
    users ||--o{ contract_participants : joins
    contracts ||--o{ contract_participants : includes
    contracts ||--o| inventories : has
    inventories ||--o{ inventory_rooms : contains
    inventory_rooms ||--o{ inventory_items : contains
```

Правила MVP:

- В договоре максимум один `OWNER` и один `TENANT`, у каждого своя учётная запись.
- У договора не больше одной исходной описи. Создавать договор, владельца
  и опись вместе будет сервис в следующем этапе.
- У квартиры максимум один договор в `ACTIVE` или `CHECKOUT`.
  Следующий черновик можно готовить заранее.
- Даты и депозит в черновике необязательны. Если обе даты указаны,
  выезд строго позже заезда. Депозит хранится в копейках, валюта пока RUB.
- Составной FK предмета не даёт сослаться на комнату другой описи.
- Состояние предмета может быть `NULL`, пока пользователь его не выбрал.
- UUID создаёт ORM при вставке. `created_at` и `updated_at` имеют серверный
  default; `updated_at` обновляется при UPDATE через SQLAlchemy.
- `ARCHIVED` требует `archived_at`, а `LOCKED` — `locked_at`.
  Счётчик `revision` пока только хранится, обновлять его будет сервис.
- Не удаляем историю каскадно. Для удаления черновика будем явно удалять
  дочерние записи после проверки прав и состояния.

Ограничения числа участников и одновременных аренд — допущения MVP.
Проверки участия, полномочий, переходов статусов, часового пояса IANA,
неизменяемости подписанной описи и увеличение ревизии появятся в сервисах.
Сами модели и `CHECK` не обеспечивают эти бизнес-правила.

## Миграции

Первая миграция — `0001_domain`. Создаём таблицы:

```bash
python -m alembic upgrade head
python -m alembic current
python -m alembic check
```

Посмотреть SQL без подключения к БД:

```bash
python -m alembic upgrade head --sql
python -m alembic downgrade head:base --sql
```

Миграция `0002_auth` добавляет `auth_challenges`, `auth_sessions` и `auth_rate_limits`.
Откат до `0001_domain` удаляет три таблицы авторизации и сохраняет предметные данные.
Полный откат до `base` удаляет все таблицы и данные. Откат проверяем на отдельной тестовой БД.
Приложение не создаёт таблицы автоматически при запуске.

Для следующих изменений моделей создаём новую миграцию:

```bash
python -m alembic revision --autogenerate -m "Описание изменений"
python -m alembic upgrade head
```

Перед применением смотрим код миграции: автогенерация может не заметить
изменения CHECK, частичных индексов и других ограничений.
`get_db()` закрывает сессию, но не делает commit за сервис.

## Интеграционные тесты

Тесты работают на отдельном контейнере `db-test` и не используют `DATABASE_URL`.
Запускаем его из `backend/`:

```bash
docker compose --profile test up -d --wait db-test
```

PowerShell:

```powershell
$env:TEST_DATABASE_URL = "postgresql+psycopg://fixsnap_test:local_test_password@127.0.0.1:5433/fixsnap_test"
python -m pytest -q -W error
Remove-Item Env:TEST_DATABASE_URL
```

Git Bash / Linux / macOS:

```bash
export TEST_DATABASE_URL="postgresql+psycopg://fixsnap_test:local_test_password@127.0.0.1:5433/fixsnap_test"
python -m pytest -q -W error
unset TEST_DATABASE_URL
```

Если порт 5433 занят, задаём `POSTGRES_TEST_PORT` в `.env` и меняем URL.
При отсутствии `TEST_DATABASE_URL` интеграционные тесты пропускаются.
Тесты принимают только имя БД `fixsnap_test`, создают свою временную схему,
проверяют upgrade/downgrade и удаляют эту схему после выполнения.
Обычные тесты откатывают свои изменения. Каждый конкурентный тест работает
со своим набором соединений в отдельной временной схеме.

```bash
docker compose --profile test stop db-test
```

Данные тестового контейнера временные. Обычная БД `db` продолжает работать.

## CI серверной части

Workflow `.github/workflows/python-ci.yml` запускается для PR в `master`,
push в `master` и `ci/python-server`, а также вручную через Actions.
Проверки Android не меняются. CI использует Python 3.12 и отдельный
временный PostgreSQL 16 (`fixsnap_test`); секреты рабочей БД не нужны.

Проверяются зависимости, Ruff, синтаксис, миграции Alembic в обе стороны,
все тесты и покрытие строк и ветвей приложения. Пропущенные тесты в CI
считаются ошибкой. Отчёты JUnit, XML и HTML
доступны в артефакте `backend-test-reports` в GitHub Actions (14 дней).
Минимальный порог покрытия пока не установлен.

Локально, из `backend`, после запуска `db-test` и настройки `TEST_DATABASE_URL`:

```bash
python -m pip install -e ".[dev]"
python -m ruff check .
python -m pytest -v -W error --strict-markers --require-postgres --cov=app --cov-branch --cov-report=term-missing --cov-report=html
```

Флаг `--require-postgres` завершает запуск ошибкой, если адрес тестовой БД
не задан. Без него локальные интеграционные тесты по-прежнему пропускаются
при отсутствии переменной. Маркер `postgres` автоматически добавляется к
тестам, использующим PostgreSQL через существующие фикстуры.

```bash
python -m pytest -m "not postgres" -q -W error
python -m pytest -m postgres --require-postgres -v -W error
```

Не используйте рабочую БД для CI или тестов. Обязательность проверки
`Backend checks` перед слиянием PR настраивается отдельно в правилах `master`.

## Демо

В локальной БД `fixsnap` после `alembic upgrade head`:

```bash
python -m app.scripts.seed_demo --confirm-local
```

Добавятся два вымышленных аккаунта, квартира, два черновика договора и две
независимые описи. Повторный запуск не перезаписывает данные. Скрипт только
для локальной разработки: не используем его на стенде с реальными аккаунтами.

Посмотреть данные (если имя пользователя и базы по умолчанию):

```bash
docker compose exec db psql -U fixsnap -d fixsnap -c "SELECT id, lifecycle_status FROM contracts;"
docker compose exec db psql -U fixsnap -d fixsnap -c "SELECT contract_id, role FROM contract_participants;"
```

## Авторизация и профиль

Для локального запуска применяем миграции командой `python -m alembic upgrade head`.
В `.env` задаём `AUTH_ENV=development`, `AUTH_OTP_PROVIDER=fake`
и три разных секрета. Для каждого ключа отдельно генерируем случайное значение:

```bash
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

Значения храним в локальном `.env`. При `AUTH_ENV=disabled` запросы,
требующие настройки авторизации, получают `503`. Тестовый провайдер
доступен в `development` и `test`. Для закрытого стенда временно
разрешён `production` при `AUTH_ALLOW_FAKE_OTP_IN_PRODUCTION=true`.
Обычный публичный production требует боевого
адаптера доставки, который пока отложен.

| Переменные | Назначение и значения по умолчанию |
| --- | --- |
| `AUTH_JWT_SECRET`, `AUTH_OTP_HMAC_SECRET`, `AUTH_RATE_LIMIT_SECRET` | Три разных ключа, каждый от 32 байт |
| `AUTH_JWT_ISSUER`, `AUTH_JWT_AUDIENCE`, `AUTH_JWT_ALGORITHM` | `fixsnap`, `fixsnap-api`, `HS256` |
| `AUTH_OTP_TIMEOUT_SECONDS`, `AUTH_OTP_TTL_SECONDS`, `AUTH_OTP_RESEND_SECONDS`, `AUTH_OTP_MAX_ATTEMPTS` | Таймаут 5 с, срок OTP 300 с, пауза 60 с на номер, 5 попыток на код |
| `AUTH_SEND_PHONE_LIMIT`, `AUTH_SEND_IP_LIMIT`, `AUTH_SEND_WINDOW_SECONDS` | 5 отправок на номер и 20 на IP за 3600 с |
| `AUTH_VERIFY_PHONE_LIMIT`, `AUTH_VERIFY_IP_LIMIT`, `AUTH_VERIFY_WINDOW_SECONDS` | 10 проверок на номер и 60 на IP за 900 с |
| `AUTH_ACCESS_TTL_SECONDS`, `AUTH_SESSION_TTL_SECONDS` | Access JWT 900 с, сессия 2592000 с с момента входа |
| `AUTH_CHALLENGE_RETENTION_DAYS`, `AUTH_SESSION_RETENTION_DAYS`, `AUTH_RATE_LIMIT_RETENTION_DAYS` | 7 дней для закрытых или истёкших challenges, 30 дней после окончания сессии, 7 дней для завершённых окон |

Все пути ниже начинаются с `/api/v1`. Для защищённых запросов отправляем
`Authorization: Bearer <access_token>`.

| Метод и путь | Тело и результат |
| --- | --- |
| `POST /auth/sms/challenges` | `{"phone":"+12025550131"}` → `201` с `challenge_id`, `expires_in`, `resend_after` |
| `POST /auth/sms/challenges/{challenge_id}/resend` | Без тела → `201` с новым ID и новыми таймерами |
| `POST /auth/sms/verify` | `{"challenge_id":"<uuid>","code":"012345"}` → `200` с парой токенов, `user` и `is_new_user` |
| `POST /auth/refresh` | `{"refresh_token":"<token>"}` → `200` с новой парой |
| `POST /auth/logout` | Bearer → `204`, текущая сессия отозвана |
| `GET /users/me` | Bearer → `200` с `id`, `phone_e164`, `full_name`, `email` |
| `PATCH /users/me` | Bearer и `full_name` или `email` → `200` с обновлённым профилем. `null` очищает поле |

Пара содержит `access_token`, `refresh_token`, `token_type: "bearer"`
и `expires_in` в секундах. После refresh сразу заменяем оба токена.
Срок сессии отсчитывается от входа. Для защищённых серверных ручек используем
`Depends(get_current_user)` из `app.modules.auth.dependencies`.

Ошибки auth и профиля возвращают объект `error` с полями `code`,
`message` и `details`. Коды API:

- `401 UNAUTHORIZED` с `WWW-Authenticate: Bearer`.
- `403 ACCOUNT_INACTIVE` после успешной проверки кода.
- `409 INVALID_STATE` для challenge, который нельзя переиздать.
- `422 VALIDATION_ERROR` для неверного формата или `422 INVALID_CODE` для недействительного кода.
- `429 RATE_LIMITED` с `Retry-After` в секундах.
- `503 SERVICE_UNAVAILABLE` при недоступности БД, доставки или настроек.

Тесты получают OTP из экземпляра fake-адаптера внутри процесса pytest.
Для проверки полного сценария используем отдельную БД `fixsnap_test` по
инструкции выше и запускаем `python -m pytest -v -W error`. После обновления
схемы проверяем `python -m alembic heads` и `python -m alembic check`.
Внутренняя функция `cleanup_expired_auth_data()` в модуле
`app.modules.auth.maintenance` удаляет устаревшие auth-записи. Для неё используем отдельную сессию БД.

При подключении реального провайдера используем TLS. На обратном прокси
ограничиваем размер тела запросов auth и частоту `POST /api/v1/auth/refresh`.
Передачу клиентского IP разрешаем только с доверенных прокси. При прямом
локальном запуске Uvicorn можно выключить разбор заголовков прокси флагом
`--no-proxy-headers`. В логах используем ID запроса и маскированный номер.

## Приглашения арендаторов

После `python -m alembic upgrade head` задайте в `.env`
`INVITATION_CODE_HMAC_SECRET` и `INVITATION_RATE_LIMIT_SECRET`. Используйте
два разных ключа от 32 байт, отдельно от ключей auth. Для генерации каждого
ключа можно использовать `python -c "import secrets; print(secrets.token_urlsafe(32))"`.
Для рабочей ссылки задайте согласованный с Android HTTPS-адрес
`INVITATION_LINK_BASE_URL`. Сервер добавляет `#token=…`, который приложение
передаёт в теле API-запроса. При пустом адресе `invite_url` равен `null`.

Все пути указаны относительно `/api/v1` и требуют `Authorization: Bearer …`.
`{contract_id}` — ID договора, `{id}` — ID приглашения.

| Метод | Путь | Результат |
|---|---|---|
| POST | `/contracts/{contract_id}/invitations` | 201, выдача по `recipient_phone` |
| GET | `/contracts/{contract_id}/invitations` | 200, список с `limit` и `offset` |
| GET | `/contracts/{contract_id}/invitations/{id}` | 200, детали |
| POST | `/contracts/{contract_id}/invitations/{id}/resend` | 201, выпуск нового приглашения |
| POST | `/contracts/{contract_id}/invitations/{id}/revoke` | 200, отзыв |
| POST | `/invitations/preview` | 200, город и срок действия |
| POST | `/invitations/accept` | 200, ID приглашения, договора, квартиры и роль `TENANT` |

Владелец оформляет одно действующее приглашение на договор в статусе `DRAFT`
без арендатора. Токен, шестизначный код и ссылка доступны при выдаче и
перевыпуске. Срок по умолчанию составляет 72 часа. Владелец пересылает их
арендатору через удобный канал. Для preview и accept передайте
`{"code":"042781"}` или `{"token":"…"}`. Номер авторизованного арендатора
должен совпадать с номером приглашения. Успешное принятие расходует оба секрета
и добавляет `TENANT`, оставляя договор в `DRAFT`.

Для чужого номера, неизвестного или отозванного секрета API возвращает
`404 INVALID_INVITATION`. Подтверждённое истечение возвращает
`410 INVITATION_EXPIRED`. Лимиты preview и accept общие, по умолчанию по
5 запросов за 15 минут на аккаунт и номер и 30 на IP. Выдача и перевыпуск
ограничены 10 запросами в час на владельца и 5 на договор. При превышении
лимита сервер возвращает `429 RATE_LIMITED` с `Retry-After` в секундах.

## Что дальше

- Подключить реального провайдера доставки OTP.
- Добавить API квартир, договоров и описи с проверкой прав.
- Реализовать сохранение ревизий описи в транзакциях.
- Подключить сервер к тестовому стенду.
