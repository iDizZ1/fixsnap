# Закрытый staging FixSnap

## Границы этапа

Стенд запускает тот же Python-пакет, что используется API и всеми worker.
PostgreSQL 16, локальное приватное хранилище, Nginx и Docker Compose.
Существующий `backend/compose.yaml` для локальной разработки/pytest не меняется.
Новые доменные таблицы не нужны: текущая вершина — `0011_notifications`.

Временное согласованное исключение для закрытого staging (сохранено на этапе 9.1): `AUTH_ENV=production` допускает `FakeOtpProvider` только при явном
`AUTH_ALLOW_FAKE_OTP_IN_PRODUCTION=true`. По умолчанию запуск с fake в
production запрещён. Стенд работает только с синтетическими данными,
за TLS и обязательной проверкой клиентского сертификата (mTLS).
Это не публичный production; настоящая доставка кодов не реализована.
Fake-провайдер хранит случайный код в памяти своего тестового экземпляра;
HTTP не раскрывает код, нет универсального кода, не добавляется обход входа.
[`DemoOTP`](demo-otp.md) предназначен только для отдельного локального
dev/test-окружения и запрещён здесь, даже при явном разрешении fake.
Для staging используются изолированные интеграционные тесты с внедрённым
fake-провайдером; полноценный вход двух устройств остаётся приёмкой 9.7/9.8.
STUB уведомлений только имитирует обработку, не делает внешнюю отправку.

Высокая доступность, автоматический CI/CD, внешний мониторинг/оповещения,
шифрованные резервные копии по расписанию и измеренный restore относятся
к следующим этапам. Не включайте рабочие пользовательские данные до их
приёмки и подключения реального OTP.

## 1. Подготовка Linux-хоста

- Docker Engine и Docker Compose V2; права на Docker только у оператора.
- Закрытая сеть/VPN, DNS-имя стенда, сертификат сервера и отдельный
  закрытый удостоверяющий центр клиентских сертификатов команды.
- Достаточно места для двух постоянных volumes и временных файлов.
  Начальные лимиты памяти контейнеров указаны в compose; учитывайте
  суммарные лимиты, в частности 3 ГиБ для процесса PDF. Следите за
  ресурсами; лимиты не заменяют измерение реальной нагрузки.
- По умолчанию публикуются только 80/443 Nginx на 127.0.0.1. Для доступа
  с устройств выберите IP интерфейса VPN и ограничьте доступ firewall.
  Не подключайте к стенду production-БД, production-bucket или реальные номера.
- Постоянный адрес Nginx в отдельной сети по умолчанию 172.30.94.2,
  подсеть 172.30.94.0/28. При конфликте с VPN/LAN задайте свободную
  подсеть и адрес из неё вместе, до запуска. API доверяет заголовкам
  Uvicorn только с этого адреса. БД и workers находятся в backend-сети.

Из каталога `backend`:

```bash
umask 077
cp .env.staging.example .env.staging
chmod 600 .env.staging
```

В Windows для подготовки копии:
`Copy-Item .env.staging.example .env.staging`. Основной запуск — Linux
(или Docker Desktop для изолированной локальной проверки).

Настройте `STAGING_DOMAIN` (DNS-имя без схемы), `STAGING_BIND_IP`,
`STAGING_TLS_DIR`, при необходимости порты/подсеть и тег образа.
Для каждого секретного поля создайте отдельное случайное значение
(например `openssl rand -hex 32`; не записывайте результат в Git/логи CI).
В `DATABASE_URL` вставьте тот же пароль, что и в `FIXSNAP_DB_PASSWORD`;
зарезервированные символы URL требуют percent-encoding. Формат:
`postgresql+psycopg://fixsnap:<пароль>@db:5432/fixsnap_staging`.
Административный пароль PostgreSQL отличается от пароля роли приложения;
оба от 32 символов. JWT, OTP, auth rate limit и оба ключа приглашений
разные, от 32 байт. Укажите разрешение fake только осознанно.
`TEST_DATABASE_URL` не передаётся стенду. Изменения секретов существующей
БД требуют отдельной ротации роли и согласованной замены URL; изменение
.env после первого старта не меняет пароль внутри PostgreSQL.

В `STAGING_TLS_DIR` разместите только необходимые файлы:
- `fullchain.pem` — TLS-сертификат сервера с SAN для `STAGING_DOMAIN` и цепочка;
- `privkey.pem` — закрытый ключ сервера с ограниченными правами;
- `clients-ca.pem` — доверенный публичный CA **клиентских** сертификатов.

Закрытый ключ CA в контейнер не передаётся. Каждому участнику выдаётся
отдельный клиентский сертификат и ключ вне репозитория. При отзыве доступа
замените доверенный CA/настройте CRL в соответствии с политикой команды;
не используйте общий клиентский private key. Не добавляйте private keys,
.env.staging, сертификаты и данные volumes в архивы/репозиторий. При
локальной проверке отдельный smoke-скрипт создаёт временные сертификаты сам.

## 2. Запуск

Выполняйте из `backend`, не из произвольного каталога. Явно указывайте
staging compose и его env-файл (без вывода полной конфигурации с секретами).

```bash
docker compose --env-file .env.staging -f compose.staging.yaml --profile notification-stub config --quiet
docker compose --env-file .env.staging -f compose.staging.yaml --profile notification-stub up -d --build
docker compose --env-file .env.staging -f compose.staging.yaml --profile notification-stub ps -a
```

Та же команда Compose работает в PowerShell 7/Windows с Docker Desktop.
Ожидается:
- db — healthy; при первом создании volume появляется отдельная роль
  `fixsnap` без SUPERUSER/CREATEDB/CREATEROLE;
- migrate — Exited (0); один запуск миграций, без внешнего порта.
- api — healthy; готовность включает проверку версии `alembic_version`
  по единственному head миграций, поставленным с образом.
- шесть обычных worker и notification-stub — healthy после успешного
  цикла, Nginx — healthy (проверка конфигурации).

API и worker запускаются из одного образа. Миграция использует
`pg_try_advisory_lock` сеансового уровня, при конкурирующем запуске
возвращает ненулевой exit code. API/worker зависят от успешного завершения
миграции. Не запускайте обычный `alembic upgrade` параллельно с ней.
Контроль версии схемы у worker происходит перед пачкой; для обновления
всё равно останавливайте старые процессы.

Чтобы **отключить** имитацию доставки, укажите
`NOTIFICATIONS_STUB_ENABLED=false` и запускайте Compose без
`--profile notification-stub` (остановите уже запущенный notifications).
Входящие карточки по-прежнему создаются, внешняя доставка отсутствует.
При включении STUB требуется флаг разрешения fake, профиль и `--stub`.

## 3. Проверка HTTPS

При DNS, указывающем на сервер, с доверенным CA сервера и личным
клиентским сертификатом (не копируйте приватный ключ в APK):

```bash
curl --cacert /secure/server-ca.pem --cert /secure/teammate.pem \
  --key /secure/teammate.key https://fixsnap.staging.test/api/v1/health
curl --cacert /secure/server-ca.pem --cert /secure/teammate.pem \
  --key /secure/teammate.key https://fixsnap.staging.test/api/v1/ready
```

Если DNS ещё нет, укажите `--resolve fixsnap.staging.test:443:127.0.0.1`
при локальной проверке или адрес VPN. При нестандартном порте
используйте его в URL и `--resolve`. Не используйте `curl -k`.
На Windows используйте `curl.exe` (синтаксис команд в одну строку).

`health` проверяет API без БД, `ready` — БД и её схему;
неготовая/старшая/отсутствующая схема даёт 503 без раскрытия версии.
Без сертификата доступ к API отклоняется. Неправильный Host отклоняется.
Без JWT приватное API остаётся закрытым даже с клиентским сертификатом.
Nginx перенаправляет HTTP на HTTPS с установленным именем и портом;
не публикует Swagger/OpenAPI. Нативному Android CORS не требуется;
разрешающий всем origins CORS не включён. Подключение mTLS-доступа
к Android согласовать до 9.7, либо сменить политику доступа после 9.1.

Ограничения прокси: 11 МиБ полного тела (10 МиБ изображения плюс
multipart), 60 с между чтениями тела, 10 с для заголовков, 75 с между
ответами upstream, до 8 активных запросов одновременно на IP и на весь стенд, 20 запросов/с
на IP с burst 30 и дополнительный auth-лимит 3/с burst 10.
Приложение дополнительно проверяет суммарный размер и время приёма,
ограничивает части multipart существующим списком разрешённых полей,
применяет лимиты номера/IP и загрузок. При NAT несколько участников
могут делить IP-лимит; измеряйте перед изменением. 413 и 429 прокси
имеют JSON-формат ошибок; для 429 передаётся Retry-After. Ошибки
соединения с upstream 502/504 прокси преобразует в безопасный JSON 503.
Адрес и протокол клиента на API задаются только Nginx; произвольные
forwarded-заголовки клиента затираются.
В логах Nginx формируются только request ID, статус и время запроса;
обычный access log Uvicorn отключён. Полноценная корреляция логов — 9.6.

## 4. Диагностика, остановка, обновление

```bash
docker compose --env-file .env.staging -f compose.staging.yaml --profile notification-stub logs --tail 100 migrate
docker compose --env-file .env.staging -f compose.staging.yaml --profile notification-stub logs --tail 100 documents
docker compose --env-file .env.staging -f compose.staging.yaml --profile notification-stub exec proxy nginx -t
docker compose --env-file .env.staging -f compose.staging.yaml --profile notification-stub exec documents python -m app.scripts.background_workers documents --stats
docker compose --env-file .env.staging -f compose.staging.yaml --profile notification-stub restart documents
docker compose --env-file .env.staging -f compose.staging.yaml --profile notification-stub down
```

Обычный `down` **без** `-v` сохраняет named volumes. Не удаляйте
PostgreSQL/storage volumes и ссылки на файлы подписанных актов. Для
локального storage API/worker используют один volume
`/var/lib/fixsnap/storage`: UID/GID 10001, без публичной выдачи файлов.
В контейнере не пишем вне volume и ограниченного /tmp. S3-реализация
сохраняется в коде; переключение Compose на S3 с ограниченными
credentials, сетью и отдельным bucket — отдельная настройка, не входит
в проверенный локальный вариант.

При unhealthy:
- БД: проверить пароль, состояние контейнера, свободное место/права volume.
  При старте с неправильными параметрами не удалять существующие данные.
- Миграция: смотреть безопасный код ошибки и состояние БД. Ошибка lock
  требует устранить конкурирующий запуск, не повторять параллельно.
  Перед новым релизом делать резервную копию БД **и** storage.
- Worker: проверить `ps`, `logs`, `--stats`; heartbeat обновляется только
  после успешного цикла. Допустимый возраст 960 с учитывает дедлайн 600 с
  и паузы до 300 с; отдельное отсутствие/возраст heartbeat даёт unhealthy.
  Docker restart policy восстанавливает завершившийся процесс, но сама
  по себе не перезапускает unhealthy-контейнер. При зависшем/неуспешном
  процессе перезапустите unit вручную после диагностики. Внутренний
  надзор из 9.3 ограничивает дедлайн и подбирает просроченные lease.
- Nginx: проверить сертификат, CA, DNS (`nginx -t`). Сертификаты
  продлеваются оператором: заменить файлы, проверить срок сертификата
  (`openssl x509 -in fullchain.pem -noout -checkend 604800`), выполнить
  `docker compose ... exec proxy nginx -t` затем `nginx -s reload` внутри
  контейнера. Никаких автоматических открытых портов ACME на закрытом стенде.
- При отказе storage проверить доступ под UID 10001. Не удалять объекты
  UNKNOWN, READY PDF или фотографии руками ради зелёной метрики.

Обновление 9.4 пока ручное: зафиксировать версию исходников/образа (для релиза задавать
`FIXSNAP_IMAGE=fixsnap-backend:<git-sha>`),
остановить старые API и worker, сделать согласованные backup БД/storage,
запустить `up -d --build` одной командой, проверить миграцию и readiness,
затем smoke. При неуспехе использовать предыдущий **совместимый** образ и
проверять версию БД; несовместимая миграция требует forward-fix или
согласованного restore. Автоматический destructive downgrade запрещён.
Не передавайте вывод `docker compose config`/inspect с env в публичные логи.

## 5. Проверки и незакрытые пункты

Из `backend` обычный CI не меняется:

```powershell
python -m pip install -e ".[dev]"
python -m pip check
python -m ruff check .
python -m compileall -q app tests alembic
docker compose --profile test up -d --wait db-test
$env:TEST_DATABASE_URL = "postgresql+psycopg://fixsnap_test:local_test_password@127.0.0.1:5433/fixsnap_test"
python -m pytest -v -W error --strict-markers --require-postgres
Remove-Item Env:TEST_DATABASE_URL
```

В Linux, при установленном Docker Compose, OpenSSL, curl и Bash:

```bash
bash ops/scripts/smoke-staging.sh --confirm-disposable
```

Он создаёт уникальный временный проект со своей БД/volumes/сертификатами,
проверяет успешность миграции, проверку сертификатов, лимит тела,
отсутствие публичного порта БД/API, 401, отказ БД, готовность после
восстановления, перезапуск worker и пересоздание API. Удаляет только
свой disposable проект и данные; не запускайте на хосте с недостатком
ресурсов. Порты smoke по умолчанию 18080/18443, подсеть 172.30.95.0/28;
при конфликте настройте SMOKE_HTTP_PORT/SMOKE_HTTPS_PORT и пару
SMOKE_EDGE_SUBNET/SMOKE_PROXY_IP.

Проверки 9.4, требующие фактического стенда:
- успешная сборка Docker-образа и запуск всех контейнеров;
- успешный smoke с временным тестовым TLS, затем с сертификатами команды;
- контроль восстановления после reboot, истечения TLS, роста очереди,
  заполнения диска; отдельно подтвердить ограничение памяти PDF;
- реальный HTTPS-доступ с устройства, но OTP-вход и подписи пока
  не считать успешными без 9.1; замедление S3 не применяется к локальному
  варианту, отдельно проверить при переходе на S3.

Не объявлять полноценный внешний staging-MVP и не отмечать live smoke,
reboot или restore пройденными без фактических результатов.
