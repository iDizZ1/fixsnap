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
Роутеры уже подключены, но бизнес-эндпоинтов пока нет.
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

Откат `python -m alembic downgrade base` удаляет все семь таблиц и их данные.
Проверяем его только на пустой или отдельной тестовой БД.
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
Каждый тест откатывает свои изменения. Рабочие данные не затрагиваются.

```bash
docker compose --profile test stop db-test
```

Данные тестового контейнера временные. Обычная БД `db` продолжает работать.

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

## Что дальше

- Реализовать SMS-вход, сессии, приглашения и JWT.
- Добавить API квартир, договоров и описи с проверкой прав.
- Реализовать сохранение ревизий описи в транзакциях.
- Подключить сервер к тестовому стенду.

Бизнес-эндпоинты пока не открываем: серверные проверки прав ещё не готовы.
