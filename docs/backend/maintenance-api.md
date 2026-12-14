# Заявки о поломках и история предмета

Все пути указаны относительно `/api/v1`. Нужен заголовок `Authorization: Bearer <access_token>`.
Ответы приватные, включая фотографии и ошибки. Схемы полей доступны в `/openapi.json`.

| Метод | Путь | HTTP | Назначение |
|---|---|---:|---|
| POST | `/contracts/{contract_id}/maintenance/requests` | 201 | Создать черновик заявки. |
| GET | `/contracts/{contract_id}/maintenance/requests` | 200 | Список доступных заявок договора. |
| GET | `/contracts/{contract_id}/maintenance/requests/{request_id}` | 200 | Подробная карточка, фотографии, версия и доступные действия. |
| PATCH | `/contracts/{contract_id}/maintenance/requests/{request_id}` | 200 | Изменить описание, заявленное состояние и срочность черновика. |
| DELETE | `/contracts/{contract_id}/maintenance/requests/{request_id}?expected_version=...` | 200 | Отменить неопубликованный черновик, логически удалить его фото. |
| POST | `/contracts/{contract_id}/maintenance/requests/{request_id}/photos` | 201 | Прикрепить одну фотографию BEFORE или AFTER. |
| DELETE | `/contracts/{contract_id}/maintenance/requests/{request_id}/photos/{media_id}?expected_version=...` | 200 | Удалить фото BEFORE неопубликованного черновика. |
| GET | `/maintenance-photos/{media_id}/content` | 200 | Авторизованная потоковая выдача фото обслуживания. |
| POST | `/contracts/{contract_id}/maintenance/requests/{request_id}/submit` | 200 | Опубликовать заявку и выбрать вариант действий. |
| POST | `/contracts/{contract_id}/maintenance/requests/{request_id}/repair-option` | 200 | Изменить вариант действий в OPEN. |
| POST | `/contracts/{contract_id}/maintenance/requests/{request_id}/respond` | 200 | Ответ владельца. |
| POST | `/contracts/{contract_id}/maintenance/requests/{request_id}/comments` | 200 | Добавить неизменяемый комментарий. |
| POST | `/contracts/{contract_id}/maintenance/requests/{request_id}/resolve` | 200 | Зафиксировать результат работ и наблюдение. |
| POST | `/contracts/{contract_id}/maintenance/requests/{request_id}/close` | 200 | Закрыть заявку с зафиксированным результатом. |
| GET | `/contracts/{contract_id}/maintenance/requests/{request_id}/events` | 200 | Доступные события конкретной заявки. |
| GET | `/contracts/{contract_id}/maintenance/items/{item_id}/history` | 200 | Исходное состояние и история наблюдений/ссылки на заявки предмета. |
| GET | `/contracts/{contract_id}/maintenance/history` | 200 | Опубликованные события обслуживания договора. |

## Права и жизненный цикл

Роль определяется участием в договоре. Рабочий сценарий доступен при ACTIVE и LOCKED
после двух действующих подписей одной редакции MOVE_IN. Предмет и комната должны
присутствовать в этой описи и подписанном снимке. При разногласии обе позиции
остаются в акте. Повторная поломка оформляется отдельной заявкой.

- Арендатор видит собственные DRAFT и CANCELLED. До публикации он может исправлять
  черновик, добавлять и удалять BEFORE либо отменить заявку. Отмена удаляет активные
  привязки фотографий и ставит хранилищу задачу очистки. События остаются у автора.
- Для публикации нужны 1–5 BEFORE. NOTIFY_OWNER открывает OPEN и сохраняет
  обращение без внешней доставки. SELF_REPAIR сразу переводит в IN_PROGRESS.
  RECORD_ONLY закрывает заявку с RECORDED_ONLY и одним наблюдением о проблеме.
- В OPEN автор может изменить вариант. Владелец отвечает с обязательным комментарием.
  CALL_TECHNICIAN и SELF_REPAIR_COMPENSATED переводят в IN_PROGRESS.
  NOT_MY_CASE оставляет OPEN, возможен следующий ответ. При срочности доступен
  только NOTIFY_OWNER, предложение самостоятельного ремонта с компенсацией исключено.
- В OPEN, IN_PROGRESS и RESOLVED обе стороны могут комментировать.
  В IN_PROGRESS участники добавляют AFTER. Для RESOLVED нужны 1–5 AFTER, текст,
  состояние и результат REPAIRED, PARTIALLY_REPAIRED или NOT_REPAIRED.
  Любой участник может закрыть RESOLVED, указав при желании комментарий.
  CLOSED и CANCELLED окончательны. Публичные фотографии неизменяемы.
- При CHECKOUT и ARCHIVED сохраняется чтение и отмена своего черновика.
  Открытые заявки не мешают выезду. Переход к выезду должен захватывать
  ту же блокировку договора. Договоры DRAFT и CANCELLED не обслуживаются.

Срочность, источник фото и результат указывает пользователь. Сервер не определяет
безопасность работ, не санкционирует ремонт, не начисляет компенсацию, не меняет
депозит и не вызывает экстренные службы. AI и внешних уведомлений нет.

## Пример для Android

Создание через POST в коллекцию заявок.

```json
{"inventory_item_id":"4e5cf7a2-16aa-4484-9281-f5971549e631","description":"Холодильник не охлаждает","reported_condition":"NOT_WORKING","is_urgent":false}
```

Фрагмент карточки в ответе 201.

```json
{"id":"72fef589-143f-4b6a-9c2a-3ca60c646e5c","version":1,"status":"DRAFT","photos":[],"allowed_actions":["EDIT_DRAFT","CANCEL","ADD_BEFORE"],"repair_options":[],"owner_responses":[]}
```

PATCH принимает только изменяемые поля описания, срочности и заявленного состояния
вместе с expected_version. Пропущенные поля сохраняются, reported_condition можно
очистить через null. Пустые изменения и лишние поля отклоняются.
Тексты после обрезки пробелов занимают от 1 до 2000 символов.

Для POST в `/photos` передайте multipart/form-data с одним полем file (JPEG, PNG, WebP),
client_upload_id (новый UUID), expected_version=1, phase=BEFORE и source=CAMERA или
GALLERY. Необязательны captured_at (ISO 8601 с часовым поясом) и angle_key до 64 символов.
Координаты и повторные поля не поддерживаются. Исходные байты сохраняют EXIF.

Фрагмент ответа 201.

```json
{"request_id":"72fef589-143f-4b6a-9c2a-3ca60c646e5c","request_version":2,"photo":{"id":"65f9d1c5-c4f5-4db4-b655-a7afcc48e9c2","phase":"BEFORE","content_type":"image/jpeg"}}
```

Пример команд для одной заявки. Каждая команда возвращает обновлённую карточку.

| Команда | JSON или параметры |
|---|---|
| submit | `{"expected_version":2,"repair_option":"NOTIFY_OWNER"}` |
| respond | `{"expected_version":3,"owner_response":"CALL_TECHNICIAN","comment":"Мастер приедет завтра"}` |
| comments | `{"expected_version":4,"comment":"Буду дома"}` |
| photos | multipart с phase=AFTER, expected_version=5 и новым client_upload_id |
| resolve | `{"expected_version":6,"result_kind":"REPAIRED","result_condition":"GOOD","resolution_text":"Охлаждение восстановлено"}` |
| close | `{"expected_version":7}` |

Для repair-option тело такое же, как для submit. Повтор текущего варианта запрещён.
Показывайте кнопки по allowed_actions, варианты по repair_options и owner_responses.
При конфликте обновите карточку. Версия заявки ограничена положительным BIGINT.
Каждая успешная команда создаёт одно событие и увеличивает версию на единицу.
Создание начинается с версии 1. Ревизия описи остаётся прежней.

При потере ответа создания перечитайте список черновиков. Для остальных команд
сверьте карточку и события. Автоматический повтор предусмотрен только для фото.
Сохраните UUID, исходную версию, байты и поля до получения ответа. Для READY
повтор с правом чтения возвращает первоначальный результат даже после закрытия
или выезда. Не откатывайте локальную версию при получении старого ответа.
Удалённое фото не восстанавливается. Байты выдаются после проверки доступа,
без публичных ссылок и Range. После начала выдачи ошибка прерывает поток.

## Списки и история

Параметры limit (1–100, по умолчанию 20) и offset (от 0). Ответ содержит items,
total, limit, offset. Фильтры списка — status, inventory_item_id, is_urgent.
Сортировка заявок по (created_at, id) убывает, событий и наблюдений по
(created_at, id) и (observed_at, id) возрастает. Фото упорядочены по (received_at, id).
Владелец видит события с SUBMITTED. История договора исключает черновые действия
для обоих участников. У автора они сохраняются в журнале конкретной заявки.

Для этапов 7.2 и 7.3 модуль `app.modules.maintenance.history` предоставляет
`list_item_observations(db, actor, contract, item_id, params)` и
`get_maintenance_history(db, actor, contract, params, request_id=None)`.
Идентификаторы имеют тип UUID, params — Pagination. Методы проверяют права и
не завершают транзакцию. Для согласованного снимка выезда вызывайте их под
блокировкой договора и перебирайте страницы. ISSUE_REPORTED создаётся при
публикации, REPAIR_RESULT — при фиксации результата. Отсутствие состояния
в наблюдении не меняет original_condition. Исходная опись и SHA-256 акта сохраняются.

## Ошибки

| Ситуация | HTTP | Код |
|---|---:|---|
| Нет действующей авторизации | 401 | `UNAUTHORIZED` |
| Чужая/неизвестная заявка, предмет, договор или скрытый черновик | 404 | `NOT_FOUND` |
| Недостаточная роль для доступного объекта | 403 | `PERMISSION_DENIED` |
| Недопустимое состояние договора, заявки или фазы | 409 | `INVALID_STATE` |
| Устаревшая версия заявки | 409 | `MAINTENANCE_VERSION_CONFLICT` |
| Не выполнено условие обязательных фото | 409 | `MAINTENANCE_PHOTOS_REQUIRED` |
| Лимит заявок/черновиков | 409 | `MAINTENANCE_QUOTA_EXCEEDED` |
| Квота фото/объёма/незавершённых upload | 409 | `MEDIA_QUOTA_EXCEEDED` |
| Повтор незавершённой загрузки | 409 | `MEDIA_UPLOAD_IN_PROGRESS` |
| Повтор с изменённым телом/контекстом или терминальный ключ | 409 | `MEDIA_UPLOAD_CONFLICT` |
| Превышение размера запроса/файла | 413 | `MEDIA_FILE_TOO_LARGE` |
| Неподдерживаемый тип | 415 | `MEDIA_UNSUPPORTED_TYPE` |
| Некорректные поля, повреждённое изображение | 422 | `VALIDATION_ERROR` |
| БД/storage недоступны, потеря объекта | 503 | `SERVICE_UNAVAILABLE` |
| Заняты слоты загрузки | 429 | `RATE_LIMITED`, см. Retry-After |

```json
{"error":{"code":"MAINTENANCE_VERSION_CONFLICT","message":"Заявка была изменена. Обновите данные","details":{"current_version":6}}}
```

Перед выдачей версии проверяются видимость, роль и допустимость действия.
При конфликте терминального состояния возможен INVALID_STATE.

## Настройка и восстановление

Из каталога backend после настройки БД и [хранилища](storage.md) выполните
`python -m alembic upgrade head` и `python -m alembic check`.
Миграция 0007_maintenance следует за 0006_acts. Откат с данными запрещён.
Перед эксплуатацией согласуйте сроки хранения, резервное копирование БД и объектов,
доступ к EXIF и проверьте реальный S3.

| Переменная | Значение по умолчанию |
|---|---:|
| MAINTENANCE_BEFORE_MAX_PHOTOS | 5 |
| MAINTENANCE_AFTER_MAX_PHOTOS | 5 |
| MAINTENANCE_CONTRACT_MAX_BYTES | 524288000 |
| MAINTENANCE_MAX_DRAFTS | 5 |
| MAINTENANCE_MAX_REQUESTS | 200 |
| MAINTENANCE_MAX_COMMENT_LENGTH | 2000 |

Лимит заявок включает терминальные записи, объём учитывает черновики и закрытые
заявки. Действуют [общие ограничения Media](media-api.md) на размер файла,
параллелизм, незавершённые попытки, таймауты и время резервирования.

Порядок захвата — договор, опись, пользователи по ID, заявка, дочерние строки.
При резервировании после пользователей берётся advisory lock отправителя и
проверяется журнал повтора до блокировки цели. Запись объекта выполняется между
транзакциями PENDING и READY. При финализации повторно проверяются состояние,
версия, квоты и срок попытки по часам PostgreSQL. В MAINT_BEFORE и MAINT_AFTER
поле result_revision журнала хранит версию заявки. При потере подтверждения
commit проверяется журнал в отдельной сессии. БД и хранилище не имеют общей транзакции.

Регулярно запускайте `python -m app.scripts.cleanup_media --apply --limit 50`.
Для просмотра используйте `--dry-run`. При росте очереди проверьте доступность
хранилища и сроки попыток. При cleanup_blocked вручную сопоставьте резерв,
активные ссылки всех контекстов, размер и SHA-256 объекта. Не удаляйте объект
по одному статусу журнала и не используйте ключ повторно. При неопределённой
записи учитывайте позднее появление байтов. Архивирование не удаляет фотографии.
