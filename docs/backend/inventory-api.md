# Inventory API — исходная опись

Этап 3.5. Опись создаётся автоматически вместе с договором; отдельного POST для описи нет. Все операции требуют `Authorization: Bearer <access_token>`. Префикс маршрутов — `/api/v1/contracts/{contract_id}/inventory` (без завершающего слеша).

| Метод | Путь относительно префикса | Ответ |
|---|---|---|
| GET | без дополнительного пути | 200, полная опись с комнатами и предметами |
| POST | `/rooms` | 201, `room`, `inventory_revision` |
| GET | `/rooms/{room_id}` | 200, `room`, `inventory_revision` |
| PATCH | `/rooms/{room_id}` | 200, `room`, `inventory_revision` |
| DELETE | `/rooms/{room_id}` | 200, `inventory_revision` |
| PUT | `/rooms/order` | 200, `inventory_revision` |
| POST | `/rooms/{room_id}/items` | 201, `item`, `inventory_revision` |
| GET | `/items/{item_id}` | 200, `item`, `inventory_revision` |
| PATCH | `/items/{item_id}` | 200, `item`, `inventory_revision` |
| DELETE | `/items/{item_id}` | 200, `inventory_revision` |
| PUT | `/rooms/{room_id}/items/order` | 200, `inventory_revision` |

## Схемы и правила

- Опись: `id`, `contract_id`, `status`, `revision`, `locked_at`, `created_at`, `updated_at`, `can_edit`, `rooms`. `can_edit` вычисляется по общей матрице прав и не гарантирует, что произвольная команда пройдёт все бизнес-проверки.
- Комната: `id`, `inventory_id`, `name`, `kind`, `sort_order`, `created_by_user_id`, `created_at`, `updated_at`, `items`.
- Предмет: `id`, `inventory_id`, `room_id`, `name`, `category`, `condition`, `description`, `sort_order`, `created_by_user_id`, `created_at`, `updated_at`.
- Название обязательно при создании, после обрезки пробелов — 1–200 символов. `kind` и `category` — необязательные строки до 100 символов, `description` — до 4000 символов (многострочный текст допустим). Для очистки необязательного поля использовать `null`, а не пустую строку. Управляющие символы и некорректный Unicode не принимаются; в описании разрешены переводы строк и табуляция.
- `condition`: `EXCELLENT`, `GOOD`, `WORN`, `DAMAGED`, `NOT_WORKING`, `MISSING` или `null`. Значение по умолчанию — `null`.
- `sort_order`: целое число от 0 до 2147483647, по умолчанию 0. Сортировка по `(sort_order, id)`, одинаковые позиции допустимы.
- PATCH изменяет только переданные поля; необходимо передать хотя бы одно изменяемое поле. Нельзя очистить `name` или `sort_order`. Серверные поля и перенос предмета в другую комнату через PATCH запрещены.
- PUT порядка принимает полный список `ordered_ids` текущих соседей, без дубликатов, посторонних или пропущенных ID. Позиции назначаются от 0 до N−1. Для пустого списка соседей принимается пустой массив. При ошибке — 422 без изменения данных.
- DELETE комнаты удаляет её предметы и саму комнату одной транзакцией. DELETE предмета сохраняет комнату и остальные предметы. Автоматически позиции соседей не перенумеровываются. При наличии активных фотографий DELETE возвращает 409 `MEDIA_TARGET_HAS_PHOTOS` без изменения ревизии. Для комнаты проверяются также фото всех её предметов. Перед повтором удалите фото через [Media API](media-api.md).
- GET дерева выполняет предварительную проверку прав, затем читает роль, состояние, ревизию и содержимое одним SQL-запросом. GET комнаты и предмета читают только соответствующую цель в таком же согласованном снимке. Все успешные ответы имеют `Cache-Control: no-store`.

## Договорные права

| Сценарий | Чтение | Изменение |
|---|---|---|
| OWNER, договор и опись DRAFT | Да | Да |
| TENANT, опись DRAFT | 403 | 403 |
| OWNER, опись IN_REVIEW или LOCKED | Да | 409 |
| TENANT, опись IN_REVIEW или LOCKED | Да | 403 |
| OWNER, договор не DRAFT | Да | 409 |
| Посторонний или управляющий квартиры без членства в договоре | 404 | 404 |

Роль определяется в конкретном договоре. Чужой UUID комнаты или предмета в собственном договоре не позволяет получить объект. Проверки доступа выполняются до блокировок, а затем повторяются в транзакции. При чтении повторно проверяется состояние из SQL-снимка.

## Сохранение и ревизии

Любой POST/PATCH/PUT требует `expected_revision` в JSON, DELETE — в обязательном query-параметре. Ревизия — положительное целое число PostgreSQL BIGINT. Успешная команда увеличивает её ровно на 1, даже если переданные значения совпали с существующими или полный порядок не изменился. Чтение, ошибка доступа, валидации, устаревшая ревизия и rollback не изменяют счётчик.

Пример:

```http
PATCH /api/v1/contracts/{contract_id}/inventory/items/{item_id}
Authorization: Bearer <access_token>
Content-Type: application/json
```

```json
{
  "expected_revision": 5,
  "condition": "DAMAGED",
  "description": "Царапина на дверце"
}
```

Успех — HTTP 200, объект `item` и `inventory_revision: 6`. DELETE: `DELETE /api/v1/contracts/{contract_id}/inventory/items/{item_id}?expected_revision=6`.

При конфликте — HTTP 409:

```json
{
  "error": {
    "code": "INVENTORY_REVISION_CONFLICT",
    "message": "Опись уже изменилась. Обновите данные и повторите действие",
    "details": {"current_revision": 6}
  }
}
```

Клиент повторно загружает опись и решает, нужно ли применить своё изменение; автоматически подставлять текущую ревизию без проверки не следует. После потерянного ответа перечитать опись; общая идемпотентность CRUD пока не реализована.

## Интерфейс для этапа 4.2 (Media API)

```python
from app.modules.inventory.revisions import (
    bump_inventory_revision,
    check_inventory_revision,
    lock_editable_inventory,
    lock_inventory_for_edit,
)
```

- `lock_inventory_for_edit(db, contract_id, actor_id, expected_revision) -> Inventory`: проверяет доступ, блокирует `Contract → Inventory → User (FOR SHARE)`, повторно проверяет права и сравнивает свежую ревизию. При несовпадении выбрасывает существующий `RevisionConflictError(current_revision)`.
- `lock_editable_inventory(db, contract_id, actor_id) -> Inventory`: те же проверки редактируемости и блокировки без сравнения ревизии. Для нового изменения обязательно вызвать `check_inventory_revision(inventory, expected_revision)` до записи. Может использоваться для резерва/проверки журнала, пока опись редактируема. Успешный повтор уже зафиксированной загрузки — чтение результата, а не новая мутация; если опись больше не редактируема, нужна отдельная проверка права чтения и принадлежности результата, а не обход запрета редактирования.
- `bump_inventory_revision(inventory) -> int`: увеличивает ревизию на единицу; вызывать только для заблокированной описи после прикладного изменения. Не фиксирует транзакцию.
- `repository.get_room_for_inventory(db, inventory.id, room_id, lock=True)` и `get_item_for_inventory(db, inventory.id, item_id, lock=True)` проверяют цель строго в контексте уже авторизованной описи.

Сервисы самостоятельно делают `flush`, `commit` и `rollback`. Порядок блокировок для мутаций: договор → опись → аккаунт автора (`FOR SHARE`, если требуется) → комната/предмет → записи Media. Согласовать операции, затрагивающие несколько договоров или аккаунтов, отдельно. Для этапа 5 использовать тот же корневой порядок, но собственные правила перехода состояния (проверка `EDIT_INVENTORY` не подходит для всех переходов).

Не держать блокировки во время подготовки изображения или обращения к S3. После записи файла заново проверить права, ревизию и существование цели под общей блокировкой. Финализация активного фото и увеличение ревизии — одна транзакция. Пустая резервация, повтор успешно завершённой операции и очистка файлов не увеличивают ревизию. `delete_draft_room` и `delete_draft_item` проверяют активные фото под той же блокировкой. Записи журнала без активной фотографии удаление цели не блокируют.

Новых миграций, зависимостей и общих фикстур для 3.5 нет. Этап не реализует отправку описи на согласование, согласования, фотографии или подписи.

## Проверки

Из каталога `backend`:

```powershell
python -m pip install -e ".[dev]"
python -m ruff check .
docker compose --profile test up -d --wait db-test
$env:TEST_DATABASE_URL = "postgresql+psycopg://fixsnap_test:local_test_password@127.0.0.1:5433/fixsnap_test"
python -m pytest tests/inventory -v -W error --strict-markers --require-postgres
python -m pytest -v -W error --strict-markers --require-postgres
```

Конкурентные тесты используют независимые соединения, `Barrier`/`Event` и таймауты. Проверяются одна успешная мутация из двух с одинаковой ревизией, повторная проверка состояния после ожидания блокировки, согласованный SQL-снимок чтения, видимость commit общей транзакции и rollback. Переход в IN_REVIEW пока имитируется под согласованными блокировками; отмена вызывает настоящий сервис Contracts API. После реализации этапа 5 заменить имитацию перехода его реальным сервисом.
