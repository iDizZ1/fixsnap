# Закрытый стенд FixSnap 9.1

Стенд запускает PostgreSQL 16, одноразовые миграции, API, обработчик PDF и Caddy.
API, обработчик и миграции используют один образ по SHA. Тома БД, файлов и CA
принадлежат проекту Compose `fixsnap-staging`. HTTPS слушает только loopback хоста.
Внешний адрес и доступ к удалённому окружению согласуются с его владельцем.

## Настройка и запуск

Из `backend` скопируйте `.env.staging.example` в `.env.staging`. Заполняйте
секреты в локальном редакторе. Для пароля PostgreSQL, трёх ключей Auth и двух
ключей Invitations сгенерируйте шесть разных значений следующей командой,
не выводя результаты в общий терминал или журнал:

```powershell
# В изолированном терминале оператор генерирует одно значение для каждого поля.
python -c "import secrets; print(secrets.token_hex(32))"
```

Задайте `DATABASE_URL=postgresql+psycopg://<user>:<password>@db:5432/<database>`
с теми же параметрами, что у PostgreSQL. В `STAGING_IMAGE_SHA` укажите полный
`git rev-parse HEAD` чистой серверной сборки. Оставьте синтетические номера из
примера или выберите свободные в диапазоне `+12025550100`–`+12025550199`.
Если подсеть занята, измените `STAGING_EDGE_SUBNET` и `STAGING_PROXY_IP` вместе.
Параметры `STORAGE_LOCAL_ROOT` и `AUTH_TEST_MAILBOX_ROOT` относятся к контейнерам.

```powershell
$stack = @("compose","--project-name","fixsnap-staging","--env-file",".env.staging","-f","compose.staging.yaml")
docker @stack config --quiet
if ($LASTEXITCODE) { throw "Ошибка конфигурации" }
docker @stack build --pull
if ($LASTEXITCODE) { throw "Ошибка сборки" }
docker @stack up -d --wait db
if ($LASTEXITCODE) { throw "БД недоступна" }
docker @stack up -d --wait api documents proxy
if ($LASTEXITCODE) { throw "Стенд не запустился. Проверьте migrate и api." }
docker @stack ps -a
docker @stack exec api python -m app.scripts.documents stats
```

API и worker ждут успешного завершения `migrate`. Он проверяет единственный head
и запускает `upgrade head`, `current` и `check`. Для отдельного повторного
прогона используйте `docker @stack run --rm migrate`. На актуальной БД проверка
повторяется без изменения записей. Для выпуска нового SHA соберите образ,
остановите `proxy api documents`, удалите только завершённый контейнер
`docker @stack rm -f migrate`, затем выполните `up -d --wait api documents proxy`.
При ошибке миграции оставьте выпуск остановленным. Проверяйте `$LASTEXITCODE`
после каждой команды в автоматизированных сценариях.

## HTTPS для телефонов и эмулятора

Скопируйте только публичный сертификат локального CA. Выберите каталог вне Git.

```powershell
$ca = Join-Path $env:TEMP "fixsnap-staging-root.crt"
docker @stack cp proxy:/data/caddy/pki/authorities/local/root.crt $ca
python -c "import ssl,sys,urllib.request as u; print(u.urlopen('https://127.0.0.1:8443/api/v1/ready',context=ssl.create_default_context(cafile=sys.argv[1]),timeout=10).status)" $ca
python -c "import hashlib,pathlib,ssl,sys; print(hashlib.sha256(ssl.PEM_cert_to_DER_cert(pathlib.Path(sys.argv[1]).read_text())).hexdigest())" $ca
```

Сверьте отпечаток SHA-256 установленного сертификата с отпечатком DER,
который выводит последняя команда. Установите его как доверенный CA
на выделенных устройствах. Для двух телефонов подключите USB и настройте
`adb -s <serial> reverse tcp:8443 tcp:8443` для каждого. Для локального
эмулятора настройте отдельный маршрут, например
`adb -s emulator-5554 reverse tcp:8443 tcp:8443` для устройства с таким serial.
Подставьте настроенный порт, если он отличается от 8443. Проверьте
`https://127.0.0.1:8443/api/v1/ready` в браузере каждого устройства.

В этапы 10–11 передайте base URL `https://127.0.0.1:8443/api/v1/`, отпечаток CA,
псевдонимы, TTL OTP, срок работы стенда и контакт оператора. Для debug-сборки
Android добавьте сертификат этого CA в debug-ресурсы и подключите его через
`debug-overrides` в Network Security Configuration. Сохраните проверку цепочки и имени хоста. По завершении
сеанса удалите туннели командой `adb -s <serial> reverse --remove tcp:8443`
и временный CA с устройств.

## Тестовый вход и подпись

| Псевдоним | Телефон из шаблона | Роль |
| --- | --- | --- |
| `owner` | `+12025550101` | Владелец |
| `tenant` | `+12025550102` | Арендатор |
| `outsider` | `+12025550103` | Проверка изоляции |

После запроса кода оператор выполняет интерактивную команду
`docker @stack exec api python -m app.scripts.test_otp read --alias owner`.
Код выдаётся один раз. Используйте его для того challenge, который только что
запросили. Вход и подпись запускайте последовательно, каждый со своим кодом.
По умолчанию OTP действует 300 секунд. Для повторной выдачи соблюдайте
`resend_after`, сервер продолжает учитывать попытки. Tmpfs очищается при
остановке контейнера и исключается из резервных копий. Выдачу доступа к Docker
оставьте оператору. На устройства передаются только псевдонимы и коды по запросу.

## Проверка и восстановление

Активируйте Python 3.12 с backend dev-зависимостями. Проверьте зависимости и
код командами `python -m pip check`, `python -m ruff check .`,
`python -m compileall -q app tests alembic`. Запустите существующий
`docker compose --profile test up -d --wait db-test` с конфигурацией разработки
и отдельным `TEST_DATABASE_URL` для `fixsnap_test` на 5433. Выполните
`python -m pytest -q -W error --strict-markers --require-postgres`. Стенд
использует другую БД.

На выделенном локальном стенде выполните сквозную проверку из `backend`:

```powershell
python -m tests.staging_smoke --ca $ca
```

Откройте второй PowerShell с тем же `$stack` для чтения кодов. Проверка создаёт
договор с синтетическими данными, принимает приглашение, загружает CAMERA-фото,
подписывает акт, останавливая worker перед второй подписью, и ждёт
`QUEUED → READY`. Затем она проверяет SHA-256, недоступность договора и
файлов постороннему пользователю, различие `health` и `ready` при остановке БД
и скачивание после пересоздания контейнеров с сохранением томов.
При повторном прогоне дождитесь окончания `resend_after` после предыдущей
выдачи и соблюдайте окна лимитов. Параметры сценария перечисляет
`python -m tests.staging_smoke --help`.

Отдельно на копии стенда проверьте отказ выпуска при невалидном ключе и при
непроходимой миграции. После остановки обслуживающих сервисов принудительно
пересоздайте контейнер `migrate` с неверной конфигурацией либо с недоступной
схемой. `up -d --wait api documents proxy` должен завершиться ошибкой, новый API
не должен отвечать. Верните рабочую конфигурацию и повторите запуск через Compose.

Для диагностики используйте `docker @stack ps -a`,
`docker @stack logs --tail 100 migrate api documents proxy` и статистику
очереди. В сообщении о сбое передайте время, версию SHA, псевдоним, операцию,
HTTP-статус и безопасный код ошибки. При остановленном worker подпись продолжает
работать, просроченный lease освобождает задание для следующего процесса.
Следите за `FAILED`, `BLOCKED` и `oldest_seconds`.

Проверяйте `docker system df` и `docker @stack exec api df -h /tmp /var/lib/fixsnap/files`.
Планируйте место под сохранённые оригиналы, временные копии для вёрстки и
скачивания, итоговые PDF и PostgreSQL. Для остановки используйте
`docker @stack stop` или `docker @stack down`. Обычный перезапуск сохраняет
тома. Для резервной копии согласуйте снимки БД и приватных файлов и ограничьте
доступ к копии CA. Удаление томов и откат схемы требуют отдельного решения.
