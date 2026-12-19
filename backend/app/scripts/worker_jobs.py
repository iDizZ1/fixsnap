"""Одна ограниченная пачка и метрики для каждой фоновой команды."""

from collections import Counter
from dataclasses import asdict, dataclass, field
from uuid import UUID

from sqlalchemy import event, func, select
from sqlalchemy.orm import sessionmaker

from app.db import models  # noqa: F401 - регистрация моделей
from app.db.session import get_engine
from app.modules.auth.config import AuthMaintenanceSettings
from app.modules.auth.maintenance import cleanup_expired_auth_data, expired_records
from app.modules.contracts.models import Contract
from app.modules.documents import cleanup as document_cleanup
from app.modules.documents.config import DocumentSettings
from app.modules.documents.models import ActDocument, DocumentStorageAttempt
from app.modules.invitations.config import InvitationMaintenanceSettings
from app.modules.invitations.enums import InvitationStatus
from app.modules.invitations.models import ContractInvitation, InvitationRateLimit
from app.modules.invitations.rate_limits import expired_rate_limits, purge_rate_limits
from app.modules.invitations.service import expire_invitations
from app.modules.media import cleanup as media_cleanup
from app.modules.media.config import get_media_settings
from app.modules.media.enums import UploadState
from app.modules.media.models import MediaUpload
from app.modules.notifications.models import NotificationDelivery
from app.modules.notifications.reminders import enqueue_due_batch


@dataclass
class Batch:
    counts: dict[str, int]
    errors: int = 0
    more: bool = False
    next_cursor: str | None = None
    metrics: dict[str, int] = field(default_factory=dict)


def factory_for_workers():
    factory = sessionmaker(get_engine(), expire_on_commit=False)

    @event.listens_for(factory, "after_begin")
    def set_timeouts(_session, _transaction, connection):
        connection.exec_driver_sql("SET LOCAL lock_timeout = '5s'")
        connection.exec_driver_sql("SET LOCAL statement_timeout = '30s'")

    return factory


def clock(db):
    return db.scalar(select(func.clock_timestamp()))


def consume(run_one, limit):
    counts = Counter()
    for _ in range(limit):
        status = run_one()
        if status is None:
            break
        counts[status] += 1
    return Batch(dict(counts), counts["FAILED"] + counts["RETRY_WAIT"],
                 more=sum(counts.values()) == limit)


def run_batch(job, factory, limit, cursor):
    match job:
        case "documents":
            from app.integrations.storage.dependencies import get_storage_provider
            from app.modules.documents import worker as document_worker

            storage, settings = get_storage_provider(), DocumentSettings()
            return consume(lambda: document_worker.run_one(factory, storage, settings), limit)
        case "notifications":
            from app.modules.notifications import worker as notification_worker

            return consume(lambda: notification_worker.run_one(factory), limit)
        case "media-cleanup":
            from app.integrations.storage.dependencies import get_storage_provider

            results = media_cleanup.run_batch(
                factory, get_storage_provider(), get_media_settings(), limit,
            )
            errors = results[media_cleanup.Result.RETRY] + results[media_cleanup.Result.BLOCKED]
            return Batch({key.name: value for key, value in results.items()}, errors)
        case "document-cleanup":
            count = document_cleanup.cleanup(factory, DocumentSettings(), limit, apply=True)
            return Batch({"processed": count})
        case "invitations":
            settings = InvitationMaintenanceSettings()
            with factory() as db:
                now = clock(db)
                expired = expire_invitations(db, now, limit=limit)
                purged = purge_rate_limits(db, settings, now, limit=limit)
                db.commit()
            return Batch({"expired": expired, "rate_limits": purged})
        case "auth-cleanup":
            with factory() as db:
                counts = cleanup_expired_auth_data(
                    db, AuthMaintenanceSettings(), now=clock(db), limit=limit,
                )
            return Batch(asdict(counts))
        case "checkout-reminders":
            created, after = enqueue_due_batch(factory, limit, UUID(cursor) if cursor else None)
            return Batch({"created": created}, more=after is not None,
                         next_cursor=str(after) if after is not None else None)
    raise ValueError("Неизвестная фоновая команда")


def count(db, table, *filters):
    return db.scalar(select(func.count()).select_from(table).where(*filters))


def queue_metrics(db, table, status, next_at, lease, states, now):
    return {
        "backlog": count(db, table, status.in_(states)),
        "due": count(db, table, (next_at <= now) | (lease <= now)),
        "expired_leases": count(db, table, lease <= now),
        "failed": count(db, table, status == "FAILED"),
    }


def get_metrics(job, factory):
    with factory() as db:
        now = clock(db)
        match job:
            case "documents":
                return queue_metrics(
                    db, ActDocument, ActDocument.state, ActDocument.available_at,
                    ActDocument.lease_until, ("QUEUED", "RETRY_WAIT", "PROCESSING"), now,
                )
            case "notifications":
                delivery = NotificationDelivery
                return queue_metrics(
                    db, delivery, delivery.status, delivery.next_attempt_at, delivery.lease_until,
                    ("PENDING", "RETRY_WAIT", "PROCESSING"), now,
                )
            case "media-cleanup":
                upload = MediaUpload
                return {
                    "backlog": count(db, upload, upload.state == UploadState.CLEANUP_PENDING,
                                     ~upload.cleanup_blocked),
                    "due": count(db, upload, media_cleanup.eligible(), ~upload.cleanup_blocked),
                    "expired_leases": count(db, upload, upload.lease_until <= now),
                    "blocked": count(db, upload, upload.cleanup_blocked),
                }
            case "document-cleanup":
                attempt = DocumentStorageAttempt
                condition = (attempt.state == "ABANDONED", attempt.write_outcome == "REJECTED")
                return {
                    "backlog": count(db, attempt, *condition, attempt.next_cleanup_at.is_not(None)),
                    "expired_leases": count(db, attempt, *condition,
                                            attempt.cleanup_lease_until <= now),
                    "blocked": count(db, attempt, attempt.state == "BLOCKED"),
                }
            case "invitations":
                return {
                    "backlog": count(db, ContractInvitation,
                                     ContractInvitation.status == InvitationStatus.PENDING,
                                     ContractInvitation.expires_at <= now),
                    "rate_limits": count(db, InvitationRateLimit,
                                         expired_rate_limits(InvitationMaintenanceSettings(), now)),
                }
            case "auth-cleanup":
                records = expired_records(AuthMaintenanceSettings(), now)
                counts = {name: count(db, table, condition)
                          for name, (table, condition) in records.items()}
                return {"backlog": sum(counts.values()), **counts}
            case "checkout-reminders":
                return {"active_contracts": count(
                    db, Contract, Contract.lifecycle_status == "ACTIVE",
                )}
    raise ValueError("Неизвестная фоновая команда")
