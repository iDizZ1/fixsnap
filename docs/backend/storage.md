# Хранилище файлов FixSnap

Модуль `app.integrations.storage` реализует синхронное хранилище объектов.
Байты хранятся приватно. Вызывающий сервис отвечает за генерацию ключа,
права доступа и прикладные метаданные.

## Настройка

| Параметр | Значение по умолчанию | Назначение |
|---|---|---|
| `STORAGE_BACKEND` | `local` | Провайдер `local` или `s3` |
| `STORAGE_LOCAL_ROOT` | — | Каталог локальных файлов, обязателен для `local` |
| `STORAGE_S3_BUCKET` | — | Существующий приватный bucket, обязателен для `s3` |
| `STORAGE_S3_REGION` | цепочка AWS | Регион bucket |
| `STORAGE_S3_ENDPOINT_URL` | AWS по региону | HTTPS-адрес S3-совместимого сервиса |
| `STORAGE_S3_ALLOW_INSECURE_LOOPBACK` | `false` | Разрешение HTTP для локального smoke-теста на loopback |
| `STORAGE_S3_ADDRESSING_STYLE` | `auto` | `auto`, `path` или `virtual` |
| `STORAGE_S3_CONNECT_TIMEOUT_SECONDS` | `5` | Таймаут подключения |
| `STORAGE_S3_READ_TIMEOUT_SECONDS` | `30` | Таймаут чтения |
| `STORAGE_IMAGE_MAX_BYTES` | `10485760` | Максимум байтов фотографии |
| `STORAGE_IMAGE_MAX_WIDTH` | `8192` | Максимум столбцов пикселей |
| `STORAGE_IMAGE_MAX_HEIGHT` | `8192` | Максимум строк пикселей |
| `STORAGE_IMAGE_MAX_PIXELS` | `25000000` | Максимальная площадь изображения |

Настройки загружаются при вызове фабрики. Переменные окружения имеют
приоритет над `backend/.env`. Для AWS используются стандартные credentials
SDK. Дайте сервису доступ к чтению, записи и удалению объектов в выделенном
префиксе и необходимые права на проверку bucket. Без права `s3:ListBucket`
S3 может возвращать `403` для отсутствующего ключа. Такой ответ остаётся
ошибкой доступа. Для общего ответа `404` провайдер проверяет существование
bucket перед тем, как вернуть `False`. Используйте приватный bucket и
проверку TLS. В рабочем приложении оставляйте отладочные HTTP-логи SDK выключенными.

## Использование

```python
from uuid import uuid4

from app.integrations.storage.config import get_storage_settings
from app.integrations.storage.dependencies import get_storage_provider
from app.integrations.storage.images import prepare_image

settings = get_storage_settings()
storage = get_storage_provider()

with open("photo.jpg", "rb") as source:
    with prepare_image(source, settings, declared_content_type="image/jpeg") as (info, photo):
        stored = storage.put(
            f"images/{uuid4().hex}.{info.extension}",
            photo,
            content_type=info.content_type,
            max_bytes=settings.image_max_bytes,
        )

with storage.open(stored.key) as content:
    chunk = content.read(64 * 1024)
```

`put()` читает переданный поток с текущей позиции до EOF, не требует seek
и оставляет его открытым. Результат содержит размер, MIME и SHA-256
сохранённых байтов. Читающий код закрывает результат `open()`; после выхода
из `prepare_image()` подготовленный поток закрывается автоматически.
Для PDF можно вызвать `put()` напрямую с ключом вида
`documents/<uuid-hex>.pdf`. Ключ всегда формирует вызывающий серверный код.

Хранятся исходные JPEG, PNG и WebP, прошедшие проверку формата, размеров
и декодирования. MIME `application/octet-stream` отклоняется, если он
явно передан как заявленный тип. Если тип неизвестен, передайте `None`.
Оригиналы могут содержать EXIF и GPS. Политику их выдачи и использования
нужно определить при интеграции Media API.

## Гарантии записи и обработка ошибок

- Локальный провайдер полностью записывает временный файл, синхронизирует
  его содержимое и публикует его атомарной жёсткой ссылкой. Существующий
  ключ не заменяется. Требуется файловая система с поддержкой жёстких ссылок,
  например NTFS или ext4. Атомарная видимость и гарантии восстановления
  после аварийного отключения оборудования зависят от файловой системы.
  Ошибка удаления временного файла не отменяет успешную публикацию и не
  скрывает исходную ошибку записи. Провайдер пишет безопасное предупреждение
  без пути и содержимого. Оставшийся файл `.storage-*` недоступен через
  публичный интерфейс провайдера; удаляйте такие файлы при остановленных
  процессах записи. Не удаляйте итоговый объект из-за ошибки очистки.
  Для локальной разработки можно явно задать `STORAGE_LOCAL_ROOT` абсолютным
  путём к `backend/.storage`: этот каталог исключён из Git. В рабочем окружении
  используйте отдельный приватный каталог вне дерева исходного кода.
- На POSIX обход каталогов использует файловые дескрипторы и
  `O_NOFOLLOW`. На Windows проверяются символические ссылки и junction
  через атрибут reparse point. Защита от одновременной подмены пути
  на Windows требует ACL, запрещающих посторонним запись в корень и его
  родительские каталоги. Для обоих вариантов храните файлы вне каталога
  публичной раздачи и выделите корень сервисному аккаунту.
- S3 записывает через `PutObject` с `IfNoneMatch="*"` и SHA-256.
  Поддержка этой операции обязательна для выбранного сервиса. SDK делает
  одну попытку записи. При потере ответа или неоднозначной серверной
  ошибке `StorageWriteOutcomeUnknownError` означает, что объект мог
  сохраниться. Сервису нужно свериться с журналом загрузки и проверить
  объект по зарезервированному ключу. HTTP 409 / `ConditionalRequestConflict`
  также требует сверки: он не доказывает, что ключ занят. HTTP 412 /
  `PreconditionFailed` означает отказ условной записи и преобразуется в
  `StorageObjectAlreadyExistsError`. Не повторяйте и не удаляйте объект
  вслепую: сначала проверьте журнал, ключ, размер и SHA-256 сохранённых байтов.
  Ошибки проверки параметров SDK до отправки запроса преобразуются в
  `StorageUnavailableError`, ошибки получения credentials — в `StorageAccessError`.
  Остальные исключения `BotoCoreError` при записи консервативно трактуются
  как `StorageWriteOutcomeUnknownError`, при чтении или проверке — как
  `StorageUnavailableError`.
- `delete()` идемпотентен для достоверно отсутствующего объекта, а
  `exists()` возвращает `False` только при достоверном отсутствии.
  Сетевые ошибки, недостаток прав и неизвестный bucket возвращаются
  как типизированные ошибки. Содержимое исходных исключений SDK и
  абсолютные пути в этих ошибках не возвращаются.

## Ручная проверка S3

Подготовьте временный приватный bucket в выбранном S3-совместимом сервисе
и настройте credentials стандартным способом. Для локального HTTP-стенда
укажите endpoint `http://127.0.0.1:9000`, включите
`STORAGE_S3_ALLOW_INSECURE_LOOPBACK=true` и задайте addressing style `path`.
Из каталога `backend` выполните следующий код. Он использует новый
уникальный ключ, проверяет отказ в перезаписи, читает объект и удаляет
созданные байты после подтверждённой записи.

```python
from io import BytesIO
from uuid import uuid4

from app.integrations.storage.config import get_storage_settings
from app.integrations.storage.dependencies import get_storage_provider
from app.integrations.storage.exceptions import StorageObjectAlreadyExistsError

assert get_storage_settings().backend == "s3"
storage = get_storage_provider()
key = f"smoke/{uuid4().hex}.bin"
payload = b"fixsnap-storage-smoke"
options = {"content_type": "application/octet-stream", "max_bytes": len(payload)}
storage.put(key, BytesIO(payload), **options)
try:
    try:
        storage.put(key, BytesIO(b"overwrite"), **options)
    except StorageObjectAlreadyExistsError:
        pass
    else:
        raise AssertionError("Сервис разрешил перезапись")
    assert storage.exists(key)
    with storage.open(key) as content:
        assert content.read() == payload
finally:
    storage.delete(key)
assert not storage.exists(key)
```

Автоматический набор `python -m pytest tests/storage -W error --strict-markers`
использует временные каталоги и `botocore.stub.Stubber`. Stub подтверждает
параметры запроса и обработку ответов. Совместимость реального сервиса
подтверждается ручной проверкой для конкретного endpoint.
