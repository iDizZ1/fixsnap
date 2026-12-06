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
python -m uvicorn app.main:app --reload
```

Linux / macOS:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
cp .env.example .env
docker compose up -d --wait db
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

В тестах health/readiness подменяем зависимость БД, поэтому PostgreSQL
для них запускать не нужно. Интеграционных тестов БД пока нет.

Остановить PostgreSQL:

```bash
docker compose down
```

Данные остаются в Docker volume. Флаг `-v` удалит volume вместе с данными.

## Структура

- `app/main.py` — создание приложения FastAPI.
- `app/core/config.py` — настройки из окружения и `.env`.
- `app/db/base.py` — базовый класс ORM и правила именования ограничений.
- `app/db/session.py` — создание Engine по необходимости и сессия на запрос.
- `app/db/models.py` — импорт моделей для Alembic.
- `app/api/` — роутер `/api/v1`, health и readiness.
- `app/modules/` — auth, users, properties, contracts, inventory, invitations.
- `alembic/` — миграции БД.
- `tests/` — тесты.
- `compose.yaml` — локальный PostgreSQL. API запускаем вне Docker.

В каждом модуле `models.py` описывает таблицы, `schemas.py` — данные API,
`service.py` — бизнес-логику и транзакции, `router.py` — HTTP-маршруты.
Роутеры уже подключены, но бизнес-эндпоинтов пока нет.
Репозитории добавим, когда понадобятся.

## База данных

По `docs/product/LOGIC.md` роль пользователя зависит от договора.
Новый договор квартиры не должен менять опись предыдущей аренды.

Таблицы, которые планируем добавить:

| Модуль | Таблицы |
| --- | --- |
| users | users |
| properties | properties |
| contracts | contracts, contract_participants |
| inventory | inventories, inventory_rooms, inventory_items |
| invitations (позже) | contract_invitations |
| auth (позже) | sms_challenges, auth_sessions |

Квартира → договор → опись → комнаты → предметы.
Участники и их роли привязаны к договору. Число арендаторов, привязку
приглашения к номеру и доступ к черновику ещё нужно согласовать.

## Миграции

Когда добавим модели на основе `Base`, можно будет создать первую миграцию:

```bash
python -m alembic revision --autogenerate -m "Создание основных таблиц"
# Проверяем код миграции и ограничения перед применением.
python -m alembic upgrade head
python -m alembic current
```

Пока моделей нет, `alembic/versions/` пуст. При запуске API таблицы
автоматически не создаются.

Изменения данных выполняем в транзакциях. Перед записью проверяем участие
в договоре, роль, принадлежность объекта договору и его состояние.
`get_db()` закрывает сессию, но не делает commit за сервис.

## Что дальше

- Описать модели и сделать первую миграцию.
- Реализовать CRUD описи, SMS-вход, JWT и приглашения.
- Добавить проверку прав на договоры и интеграционные тесты.
- Развернуть тестовый стенд.

Пока есть только инфраструктура и технические маршруты. Для публичного
запуска ещё нужна авторизация и проверка прав.
