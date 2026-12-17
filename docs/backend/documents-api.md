# PDF подписанных актов

Владелец и арендатор получают один документ на редакцию акта, версию шаблона и локаль `ru-RU`. Вторая подпись создаёт задание в PostgreSQL в той же транзакции. Ошибка постановки отменяет вторую подпись. Остановленный обработчик и недоступное файловое хранилище не мешают подписать акт.

## Запуск

В каталоге `backend` используйте Python 3.12 и настройки из `.env.example`. Задайте параметры авторизации и `DATABASE_URL` для базы разработки. Для локального хранилища задайте `STORAGE_BACKEND=local` и абсолютный `STORAGE_LOCAL_ROOT`. API и worker должны работать с одной базой, одним приватным каталогом или бакетом S3 и одинаковой сборкой. Для тестов выделите отдельные базу и каталог.

```powershell
python -m pip install -e ".[dev]"
python -m pip check
python -m alembic heads
python -m alembic upgrade head
python -m alembic check
python -m app.scripts.documents backfill --dry-run --limit 100
python -m app.scripts.documents backfill --apply --limit 100
python -m uvicorn app.main:app --reload
```

Во втором терминале запустите один проход либо постоянную обработку.

```powershell
python -m app.scripts.document_worker --once --limit 10
python -m app.scripts.document_worker --poll
```

Миграция `0010_documents` создаёт очередь `act_documents` и журнал `document_storage_attempts`. При наличии записей откат запрещён. Перед обновлением сохраните резервные копии БД и приватного хранилища. Старые акты обрабатывает backfill. Команда выбирает недостающие документы и поддерживает фильтры `--kind MOVE_OUT --template-version move-out-v1`. Для продолжения после повреждённой записи укажите `--after-id <UUID редакции>` в пределах выбранного типа. После устранения причины повторите проход с начала.

## Контракт HTTP

Все пути начинаются с `/api/v1/contracts/{contract_id}`. Передавайте `Authorization: Bearer <access_token>`. Доступ сохраняется после архивирования договора. Новый арендатор квартиры и управляющий без участия в договоре получат 404. Ответы приватные, с запретом кеширования.

| Метод и путь | Ответ |
|---|---|
| POST `/acts/{revision_id}/documents` | Тело `{"template_version":"move-in-v1"}` для заезда или `{"template_version":"move-out-v1"}` для выезда. Для активной задачи вернётся 202 с Location и Retry-After 2. Для READY и FAILED вернётся 200. |
| GET `/documents` | Фильтры kind, act_revision_id, state. Параметры limit от 1 до 100 (по умолчанию 20), offset от 0. Ответ содержит items, total, limit, offset. Сначала новые документы. |
| GET `/documents/{document_id}` | Карточка документа, включая состояние и безопасную причину сбоя. |
| GET `/documents/{document_id}/content` | Проверенная копия PDF с Content-Length, Content-Disposition и nosniff. Всегда полный файл. |

Карточка содержит id, contract_id, act_id, act_revision_id, kind, revision_number, template_version, locale, state, source_snapshot_sha256, created_at, ready_at, next_attempt_at и failure. Только после публикации заполняются pdf_sha256, size_bytes, page_count и content_url. Ссылка требует обычной авторизации. Ключ объекта остаётся на сервере.

Первый POST нужен только для недостающей версии. Повтор возвращает тот же ID и сохраняет счётчики. Ошибка 422 означает некорректные параметры или несовместимый шаблон. При 409 ACT_NOT_SIGNED проверьте обе подписи. При 409 DOCUMENT_NOT_READY перечитайте карточку. Ответ 503 DOCUMENT_UNAVAILABLE означает, что опубликованные байты не удалось проверить. Не создавайте замену автоматически.

### Демонстрация

Используйте синтетические данные. Остановите worker, подпишите одну редакцию двумя участниками через Acts API. Подставьте токен, ID договора и подписанной редакции в переменные PowerShell. Убедитесь, что задача появилась без POST.

```powershell
$base = "http://127.0.0.1:8000/api/v1/contracts/$contractId"
$headers = @{ Authorization = "Bearer $token" }
$list = Invoke-RestMethod "$base/documents?act_revision_id=$revisionId" -Headers $headers
$documentId = $list.items[0].id
$list.items[0].state
python -m app.scripts.document_worker --once --limit 10
$doc = Invoke-RestMethod "$base/documents/$documentId" -Headers $headers
if ($doc.state -ne "READY") { throw $doc.state }
Invoke-WebRequest "$base/documents/$documentId/content" -Headers $headers -OutFile "fixsnap-act.pdf"
if ((Get-FileHash "fixsnap-act.pdf" -Algorithm SHA256).Hash.ToLowerInvariant() -ne $doc.pdf_sha256) {
    throw "Контрольная сумма не совпала"
}
```

Повторите скачивание со вторым токеном. Проверьте равенство хешей, затем откройте оба акта после завершения выезда. Не публикуйте документы с персональными данными в CI.

## Формирование и восстановление

Worker проверяет хеш подписанного JSON, подписи и манифест. ФИО, адрес, позиции сторон и расчёт берутся из сохранённой редакции. Даты подтверждений показываются в часовом поясе квартиры. Подтверждение кодом в FixSnap не удостоверяет доставку SMS. Криптографической подписи внутри PDF нет.

Фотографии сверяются по договору, назначению, размеру, типу и SHA-256. В приложение к акту попадают уменьшенные копии. Рядом с каждой указан хеш оригинала. Для файла целиком используется отдельный pdf_sha256. Изменение вёрстки или ресурсов требует новой версии шаблона и сохранения прежнего обработчика для старых задач.

- QUEUED и RETRY_WAIT ожидают свободного worker. PROCESSING означает временный захват на 180 секунд с продлением каждые 20 секунд. После истечения задания доступны другому процессу.
- Перед PUT создаётся запись CANDIDATE. При потере ответа worker проверяет только прежний ключ. Отсутствие файла в момент проверки допускает позднее завершение PUT. Публикация READY и ссылка REFERENCED фиксируются вместе.
- При несовпадении байтов или конфликте ключа попытка блокируется. Сверьте резервную копию, журнал и настройки доступа. Автоматическое удаление и повторная запись заблокированного объекта запрещены.
- По умолчанию допустимы пять генераций, восемь проверок неопределённой записи и два дополнительных цикла. Пауза между повторами растёт от 15 до 900 секунд. Настройки DOCUMENTS_* перечислены в `.env.example`. Лимиты по умолчанию составляют 120 секунд для процесса вёрстки, 1000 страниц, 512 МиБ исходных изображений и 50 МиБ итогового файла.

```powershell
python -m app.scripts.documents stats
python -m app.scripts.documents retry --document-id $documentId --apply
python -m app.scripts.documents cleanup --dry-run --limit 100
python -m app.scripts.documents cleanup --apply --limit 100
```

Повтор разрешён только для FAILED после устранения причины. Для WRITE_UNCONFIRMED сохраняется прежний ключ. Cleanup закрывает только ABANDONED с доказанным отказом REJECTED без удаления объектов. Следите за возрастом очереди oldest_seconds, FAILED, BLOCKED и last_error_code. Однократный запуск возвращает ненулевой код при новом терминальном сбое. Для этапа 9 предусмотрите контроль процесса, времени вёрстки и уведомления после фиксации READY.

## Проверка и поставка

```powershell
python -m ruff check .
python -m compileall -q app tests alembic
# TEST_DATABASE_URL должен указывать на отдельную PostgreSQL fixsnap_test.
python -m pytest -q -W error --strict-markers --require-postgres
python -m build --wheel
```

В чистом окружении вне исходников установите полученный wheel командой `python -m pip install <путь-к-wheel>`. Задайте настройки через окружение. Проверьте `python -m app.scripts.document_worker --help` и обработку тестового акта. В wheel включены Roboto Regular и лицензия из font-roboto 0.0.1. Контрольная сумма шрифта проверяется перед вёрсткой. Зафиксированы ReportLab 5.1.0, Pillow 12.3.0 и pypdf 7.4.0 для тестов.

## Android

После подписи загрузите список по act_revision_id и выберите нужную версию. Для активной задачи показывайте «Документ формируется» и опрашивайте карточку с паузами, учитывая next_attempt_at. Остановите опрос при закрытии экрана или терминальном состоянии. Для FAILED выведите failure.message. При 401 обновите сессию, при 404 скройте недоступный документ, при 503 предложите повторить скачивание позже.

Сохраните ответ content во временный приватный файл, проверьте размер и SHA-256. Для передачи используйте системное меню Android и локальный content URI с временным правом чтения. Не добавляйте токен в URL. Экраны Android выпускаются отдельно.
