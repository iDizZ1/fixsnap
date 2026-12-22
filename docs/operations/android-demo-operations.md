# Android Demo: запуск и проверка

## 1. Очистка старого demo-стенда

Проверьте запущенные контейнеры и тома:

```bash
docker compose -f backend/compose.yaml ps
docker volume ls | grep -E 'fixsnap|postgres' || true
```

Если старые demo-данные больше не нужны:

```bash
bash ops/scripts/reset-demo.sh --confirm-demo-reset
```

Не передавайте этой команде production env-файл. Перед удалением проверьте `FIXSNAP_DEMO_PROJECT` и `FIXSNAP_DEMO_ENV_FILE`.

## 2. Подготовка backend DemoOTP

```bash
cp backend/.env.demo.example backend/.env.demo
```

Заполните `.env.demo` готовыми demo-секретами. Для локального DemoOTP используйте номера из этого файла:

```dotenv
AUTH_DEMO_OWNER_PHONE=+79165845001
AUTH_DEMO_TENANT_PHONE=+79065234535
```

`backend/.env.demo` не коммитьте.

Создайте окружение в WSL:

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
cd ..
```

Запустите отдельную базу:

```bash
docker compose -p fixsnap-demo \
  --env-file backend/.env.demo \
  -f backend/compose.yaml up -d --wait db
```

Примените миграции и запустите API:

```bash
cd backend
set -a
source .env.demo
set +a
python -m alembic upgrade head
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

При необходимости в отдельном терминале запустите worker:

```bash
cd backend
source .venv/bin/activate
set -a
source .env.demo
set +a
python -m app.scripts.background_workers documents --poll
```

Проверьте API:

```bash
curl --fail http://127.0.0.1:8000/api/v1/ready
```

Ожидается HTTP `200`.

## 3. Подключение Android Emulator

Для стандартного Android Emulator debug URL:

```text
http://10.0.2.2:8000/
```

Проверьте доступ с Windows:

```powershell
curl.exe http://127.0.0.1:8000/api/v1/ready
```

Соберите и установите debug APK:

```bash
./gradlew :app:assembleDebug
adb install -r app/build/outputs/apk/debug/app-debug.apk
```

`10.0.2.2` используйте только для локального debug. Не переносить этот URL в release-конфигурацию.

## 4. Сценарий DemoOTP

1. Владелец вводит `AUTH_DEMO_OWNER_PHONE`.
2. Вводит первый код из `AUTH_DEMO_LOGIN_CODES`.
3. Второй пользователь вводит `AUTH_DEMO_TENANT_PHONE`.
4. Вводит второй login-код.
5. Для подписи используются коды из `AUTH_DEMO_SIGNATURE_CODES`.
6. После перезапуска приложения проверяется восстановление сессии.
7. После истечения access token проверяется автоматический refresh.


## 5. Backend-тесты

```bash
cd backend
source .venv/bin/activate
python -m ruff check .
python -m compileall -q app tests alembic
python -m pytest -q -W error --strict-markers --require-postgres
```

Проверка изоляции настроек:

```bash
python -m pytest -q \
  tests/test_auth_settings_isolation.py \
  tests/test_demo_otp_config.py
```

## 6. Android-тесты

```bash
./gradlew :app:testDebugUnitTest
./gradlew :app:connectedDebugAndroidTest
```

## 7. Ручной smoke-тест

Проверьте:

- readiness возвращает `200`;
- владелец проходит DemoOTP login;
- арендатор проходит DemoOTP login;
- неправильный код не создаёт сессию;
- действительная сессия восстанавливается после перезапуска;
- список объектов загружается с backend;
- запрос без токена получает отказ;
- access token обновляется после `401`;
- invitation соответствует backend schema;
- inventory читается по `contract_id`;
- повторная загрузка фото использует тот же `client_upload_id`;
- уведомления загружаются и отмечаются прочитанными;
- release-сборка не использует DemoOTP и локальный HTTP URL.

## 8. Завершение

```bash
bash ops/scripts/reset-demo.sh --confirm-demo-reset
```

Команда удаляет demo PostgreSQL volume и локальные demo-файлы. Не запускать её с staging или production переменными.
