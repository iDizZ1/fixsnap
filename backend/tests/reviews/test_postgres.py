from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from io import BytesIO
from threading import Barrier, Event
from uuid import uuid4

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, sessionmaker

from app.core.exceptions import AppError, ServiceUnavailableError
from app.modules.inventory.enums import InventoryStatus
from app.modules.inventory.models import Inventory
from app.modules.inventory.schemas import InventoryCommand
from app.modules.media.cleanup import Result, run_batch
from app.modules.media.enums import TargetKind, UploadState
from app.modules.media.models import MediaUpload
from app.modules.media.repository import Target
from app.modules.media.service import delete_photo, upload
from app.modules.reviews import service
from app.modules.reviews.evidence import ReviewUpload
from app.modules.reviews.models import InventoryReview, ItemReview, ReviewEvidence
from app.modules.reviews.schemas import (
    AdditionFields,
    DisputeFields,
    ResolveCommand,
    ReturnCommand,
    RoundCommand,
)
from tests.inventory.helpers import make_scenario
from tests.media.helpers import jpeg
from tests.reviews.helpers import prepare


def _committed_round(engine, storage, storage_settings, media_settings):
    with Session(engine) as db:
        scenario = make_scenario(db)
        ids = (
            scenario.owner.id, scenario.tenant.id, scenario.contract.id, scenario.inventory.id,
            scenario.item.id, scenario.other_item.id, scenario.room.id,
        )
        result = prepare(db, scenario, storage, storage_settings, media_settings, submit=True)
        return ids, result


def _request(tenant_id, contract_id, item_id, result):
    return ReviewUpload(
        tenant_id, Target(contract_id, TargetKind.ITEM, item_id),
        DisputeFields(
            review_id=result.review_id, expected_revision=result.inventory_revision,
            client_upload_id=uuid4(), source="CAMERA", comment="Указано неверное состояние",
        ),
    )


def _upload(engine, command, storage, storage_settings, media_settings):
    with Session(engine) as db:
        try:
            return upload(
                db, command, BytesIO(jpeg()), "image/jpeg", media_settings, storage_settings,
                lambda: storage,
            )
        except AppError as error:
            return error.code


def test_concurrent_confirm_uses_one_revision(
    concurrent_auth_engine, storage, storage_settings, media_settings,
):
    engine = concurrent_auth_engine
    ids, result = _committed_round(engine, storage, storage_settings, media_settings)
    _, tenant_id, contract_id, inventory_id, left_id, right_id, _ = ids
    start = Barrier(2, timeout=10)

    def confirm(item_id):
        with Session(engine) as db:
            start.wait()
            try:
                return service.confirm(db, tenant_id, contract_id, item_id, RoundCommand(
                    review_id=result.review_id, expected_revision=result.inventory_revision,
                )).inventory_revision
            except AppError as error:
                return error.code

    with ThreadPoolExecutor(max_workers=2) as pool:
        left = pool.submit(confirm, left_id)
        right = pool.submit(confirm, right_id)
        outcomes = {left.result(10), right.result(10)}
    assert outcomes == {"INVENTORY_REVISION_CONFLICT", result.inventory_revision + 1}
    with Session(engine) as db:
        assert db.get(Inventory, inventory_id).revision == result.inventory_revision + 1
        assert sorted(db.scalars(select(ItemReview.status))) == ["CONFIRMED", "PENDING"]


def test_return_during_dispute_write_queues_only_unattached_file(
    concurrent_auth_engine, storage, storage_settings, media_settings, monkeypatch,
):
    engine = concurrent_auth_engine
    ids, result = _committed_round(engine, storage, storage_settings, media_settings)
    owner_id, tenant_id, contract_id, inventory_id, item_id, _, _ = ids
    command = _request(tenant_id, contract_id, item_id, result)
    writing, release = Event(), Event()
    put = storage.put

    def pause(*args, **kwargs):
        writing.set()
        assert release.wait(10)
        return put(*args, **kwargs)

    monkeypatch.setattr(storage, "put", pause)
    with ThreadPoolExecutor(max_workers=2) as pool:
        pending = pool.submit(_upload, engine, command, storage, storage_settings, media_settings)
        try:
            assert writing.wait(10)
            with Session(engine) as db:
                returned = service.return_to_draft(db, owner_id, contract_id, ReturnCommand(
                    review_id=result.review_id, expected_revision=result.inventory_revision,
                    reason="Дополнение описи",
                ))
                assert returned.inventory_revision == result.inventory_revision + 1
        finally:
            release.set()
        assert pending.result(10) == "INVALID_STATE"

    with Session(engine) as db:
        journal = db.scalar(select(MediaUpload).where(
            MediaUpload.client_upload_id == command.client_id,
        ))
        cleanup_key = journal.storage_key
        assert journal.state == UploadState.CLEANUP_PENDING
        assert db.get(Inventory, inventory_id).status == "DRAFT"
        assert db.get(InventoryReview, result.review_id).state == "RETURNED"
        assert db.scalar(select(func.count()).select_from(ReviewEvidence)) == 0
        assert set(db.scalars(select(ItemReview.status))) == {"PENDING"}
    outcomes = run_batch(sessionmaker(engine), storage, media_settings, limit=10)
    assert outcomes[Result.DELETED] == 1
    assert storage.delete_keys == [cleanup_key]


def test_exact_retry_and_room_confirmation_race(
    concurrent_auth_engine, storage, storage_settings, media_settings, monkeypatch,
):
    engine = concurrent_auth_engine
    ids, result = _committed_round(engine, storage, storage_settings, media_settings)
    _, tenant_id, contract_id, inventory_id, item_id, _, room_id = ids
    command = _request(tenant_id, contract_id, item_id, result)
    writing, release = Event(), Event()
    put = storage.put

    def pause(*args, **kwargs):
        writing.set()
        assert release.wait(10)
        return put(*args, **kwargs)

    monkeypatch.setattr(storage, "put", pause)
    args = (engine, command, storage, storage_settings, media_settings)
    with ThreadPoolExecutor(max_workers=2) as pool:
        pending = pool.submit(_upload, *args)
        try:
            assert writing.wait(10)
            assert pool.submit(_upload, *args).result(10) == "MEDIA_UPLOAD_IN_PROGRESS"
            with Session(engine) as db:
                confirmed = service.confirm_room(db, tenant_id, contract_id, room_id, RoundCommand(
                    review_id=result.review_id, expected_revision=result.inventory_revision,
                ))
                assert confirmed.confirmed == 1
        finally:
            release.set()
        assert pending.result(10) == "INVENTORY_REVISION_CONFLICT"
    with Session(engine) as db:
        assert db.get(Inventory, inventory_id).revision == result.inventory_revision + 1
        assert db.scalar(select(func.count()).select_from(ReviewEvidence)) == 0
        assert db.scalar(select(MediaUpload.state).where(
            MediaUpload.client_upload_id == command.client_id,
        )) == UploadState.CLEANUP_PENDING
    assert len(storage.put_keys) == 3


@pytest.mark.parametrize("pause_at", ["require_new", "lock_inventory"])
@pytest.mark.parametrize("kind", ["dispute", "addition"])
@pytest.mark.parametrize("after", ["same", "locked", "different", "returned"])
def test_retry_after_initial_lookup_miss(
    concurrent_auth_engine, storage, storage_settings, media_settings, monkeypatch,
    pause_at, kind, after,
):
    engine = concurrent_auth_engine
    ids, result = _committed_round(engine, storage, storage_settings, media_settings)
    owner, tenant, contract, inventory_id, item, _, room = ids
    if kind == "dispute":
        command = _request(tenant, contract, item, result)
    else:
        command = ReviewUpload(tenant, Target(contract, TargetKind.ROOM, room), AdditionFields(
            review_id=result.review_id, expected_revision=result.inventory_revision,
            client_upload_id=uuid4(), source="CAMERA", name="Светильник", condition="GOOD",
            comment="Пропущенный предмет",
        ))
    retry = ReviewUpload(command.actor_id, command.target, command.fields.model_copy(
        update={"comment": "Другая позиция"} if after == "different" else {},
    ))
    reached, release = Event(), Event()
    original = getattr(ReviewUpload, pause_at)

    def pause(self, db):
        if self is retry:
            reached.set()
            assert release.wait(10)
        return original(self, db)

    monkeypatch.setattr(ReviewUpload, pause_at, pause)
    with ThreadPoolExecutor(max_workers=2) as pool:
        pending = pool.submit(_upload, engine, retry, storage, storage_settings, media_settings)
        try:
            assert reached.wait(10)
            winner = pool.submit(
                _upload, engine, command, storage, storage_settings, media_settings,
            ).result(10)
            assert winner.inventory_revision == result.inventory_revision + 1
            if after == "locked":
                # Имитация этапа 6: новая мутация запрещена, чтение ещё доступно.
                with Session(engine) as db:
                    inventory = db.get(Inventory, inventory_id, with_for_update=True)
                    inventory.status = InventoryStatus.LOCKED
                    inventory.locked_at = datetime.now(UTC)
                    db.commit()
            elif after == "returned":
                with Session(engine) as db:
                    service.return_to_draft(db, owner, contract, ReturnCommand(
                        review_id=result.review_id, expected_revision=winner.inventory_revision,
                        reason="Вернуть на доработку",
                    ))
        finally:
            release.set()
        replay = pending.result(10)
    if after == "different":
        assert replay == "MEDIA_UPLOAD_CONFLICT"
    elif after == "returned":
        assert replay == "PERMISSION_DENIED"
    else:
        assert replay == winner
    with Session(engine) as db:
        expected = winner.inventory_revision + int(after == "returned")
        assert db.get(Inventory, inventory_id).revision == expected
        assert db.scalar(select(func.count()).select_from(ReviewEvidence)) == 1
        entry = db.scalar(select(MediaUpload).where(
            MediaUpload.actor_id == tenant, MediaUpload.client_upload_id == command.client_id,
        ))
        assert entry.state == UploadState.READY
        assert entry.media_id == winner.evidence.id
        assert entry.result_revision == winner.inventory_revision
    assert len(storage.put_keys) == 3
    assert not storage.delete_keys


@pytest.mark.parametrize("competitor", ["submit", "delete_photo"])
def test_submit_serializes_with_media(
    concurrent_auth_engine, storage, storage_settings, media_settings, competitor,
):
    engine = concurrent_auth_engine
    with Session(engine) as db:
        scenario = make_scenario(db)
        owner_id, contract_id = scenario.owner.id, scenario.contract.id
        revision = prepare(db, scenario, storage, storage_settings, media_settings)
        media_id = db.scalar(select(MediaUpload.media_id).where(
            MediaUpload.contract_id == contract_id, MediaUpload.target_id == scenario.room.id,
        ))
    start = Barrier(2, timeout=10)

    def act(action):
        with Session(engine) as db:
            start.wait()
            try:
                if action == "submit":
                    service.submit(db, owner_id, contract_id, InventoryCommand(
                        expected_revision=revision,
                    ))
                else:
                    delete_photo(db, owner_id, media_id, revision)
                return action
            except AppError as error:
                return error.code

    with ThreadPoolExecutor(max_workers=2) as pool:
        left = pool.submit(act, "submit")
        right = pool.submit(act, competitor)
        results = [left.result(10), right.result(10)]
    with Session(engine) as db:
        inv = db.scalar(select(Inventory).where(Inventory.contract_id == contract_id))
        assert inv.revision == revision + 1
        if "submit" in results:
            assert inv.status == "IN_REVIEW"
            assert db.scalar(select(func.count()).select_from(InventoryReview)) == 1
            assert results.count("submit") == 1
        else:
            assert results == ["INVENTORY_REVISION_CONFLICT", "delete_photo"]
            assert inv.status == "DRAFT"
            assert db.scalar(select(InventoryReview.id)) is None


def test_concurrent_owner_resolutions(
    concurrent_auth_engine, storage, storage_settings, media_settings,
):
    engine = concurrent_auth_engine
    ids, result = _committed_round(engine, storage, storage_settings, media_settings)
    owner, tenant, contract, inventory_id, item, _, _ = ids
    command = _request(tenant, contract, item, result)
    disputed = _upload(engine, command, storage, storage_settings, media_settings)
    start = Barrier(2, timeout=10)

    def resolve(decision):
        with Session(engine) as db:
            start.wait()
            try:
                return service.resolve(db, owner, contract, item, ResolveCommand(
                    review_id=result.review_id, expected_revision=disputed.inventory_revision,
                    decision=decision, comment="Позиция владельца",
                )).item.review_status
            except AppError as error:
                return error.code

    with ThreadPoolExecutor(max_workers=2) as pool:
        left = pool.submit(resolve, "ACCEPT_CHANGE")
        right = pool.submit(resolve, "KEEP_AS_IS")
        outcomes = [left.result(10), right.result(10)]
    assert outcomes.count("INVENTORY_REVISION_CONFLICT") == 1
    with Session(engine) as db:
        assert db.get(Inventory, inventory_id).revision == disputed.inventory_revision + 1
        position = db.scalar(select(ItemReview).where(ItemReview.item_id == item))
        assert position.status in {"CONFIRMED", "DISAGREEMENT"}
        assert position.status in outcomes
        assert position.tenant_comment == command.fields.comment
        assert db.scalar(select(func.count()).select_from(ReviewEvidence)) == 1


@pytest.mark.parametrize("persist", [False, True])
def test_evidence_commit_recovery(
    concurrent_auth_engine, storage, storage_settings, media_settings, persist,
):
    engine = concurrent_auth_engine
    ids, result = _committed_round(engine, storage, storage_settings, media_settings)
    _, tenant, contract, inventory_id, item, _, _ = ids
    command = _request(tenant, contract, item, result)

    class InterruptedCommit(Session):
        count = 0

        def commit(self):
            self.count += 1
            if self.count == 2:
                if persist:
                    super().commit()
                raise OperationalError(None, None, RuntimeError("Утерян ответ COMMIT"))
            return super().commit()

    with InterruptedCommit(engine) as db:
        if persist:
            completed = upload(db, command, BytesIO(jpeg()), None, media_settings,
                               storage_settings, lambda: storage)
            assert completed.inventory_revision == result.inventory_revision + 1
        else:
            with pytest.raises(ServiceUnavailableError):
                upload(db, command, BytesIO(jpeg()), None, media_settings,
                       storage_settings, lambda: storage)
    with Session(engine) as db:
        assert db.get(Inventory, inventory_id).revision == result.inventory_revision + persist
        assert db.scalar(select(func.count()).select_from(ReviewEvidence)) == int(persist)
        state = db.scalar(select(MediaUpload.state).where(
            MediaUpload.client_upload_id == command.client_id,
        ))
        assert state == (UploadState.READY if persist else UploadState.CLEANUP_PENDING)


def test_historical_evidence_quota_and_cleanup_guard(
    concurrent_auth_engine, storage, storage_settings, media_settings,
):
    engine = concurrent_auth_engine
    ids, result = _committed_round(engine, storage, storage_settings, media_settings)
    owner, tenant, contract, _, item, _, _ = ids
    first = _request(tenant, contract, item, result)
    evidence = _upload(engine, first, storage, storage_settings, media_settings)
    with Session(engine) as db:
        returned = service.return_to_draft(db, owner, contract, ReturnCommand(
            review_id=result.review_id, expected_revision=evidence.inventory_revision,
            reason="Начать новый раунд",
        ))
        new_round = service.submit(db, owner, contract, InventoryCommand(
            expected_revision=returned.inventory_revision,
        ))
    limited = media_settings.model_copy(update={"review_evidence_max_bytes": len(jpeg())})
    assert _upload(
        engine, _request(tenant, contract, item, new_round), storage, storage_settings, limited,
    ) == "MEDIA_QUOTA_EXCEEDED"

    with Session(engine) as db:
        # Имитация повреждённого журнала. Ссылка на доказательство защищает файл.
        journal = db.scalar(
            select(MediaUpload).where(MediaUpload.client_upload_id == first.client_id),
        )
        original_key = journal.storage_key
        due = db.scalar(select(func.clock_timestamp()))
        journal.state = UploadState.CLEANUP_PENDING
        journal.next_cleanup_at = due
        db.commit()
    result = run_batch(sessionmaker(engine), storage, media_settings, limit=10)
    assert result[Result.BLOCKED] == 1
    assert storage.exists(original_key) and not storage.delete_keys
