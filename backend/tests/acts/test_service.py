from datetime import UTC, datetime, timedelta
from io import BytesIO
from uuid import uuid4

import pytest
from sqlalchemy import func, select

from app.core.exceptions import NotFoundError, PermissionDeniedError
from app.integrations.otp.base import DeliveryOutcome, DeliveryResult
from app.modules.acts import challenges, schemas, service, signing
from app.modules.acts.exceptions import (
    ActFrozenError,
    ActNotReadyError,
    ActRevisionConflictError,
    CurrentContractExistsError,
    InvalidSignatureCodeError,
)
from app.modules.acts.models import ActRevision, ActSignature, SignatureChallenge
from app.modules.acts.security import snapshot_digest
from app.modules.contracts.enums import ContractStatus
from app.modules.inventory.enums import InventoryStatus
from app.modules.media.enums import TargetKind
from app.modules.media.repository import Target
from app.modules.media.service import upload
from app.modules.reviews import service as reviews
from app.modules.reviews.evidence import ReviewUpload
from app.modules.reviews.schemas import DisputeFields, ResolveCommand, ReturnCommand
from tests.acts.helpers import IP, complete_terms, issue, sign
from tests.media.helpers import jpeg
from tests.reviews.helpers import prepare


def _prepare(db, scenario, act):
    return service.prepare_move_in(
        db, scenario.owner.id, scenario.contract.id,
        schemas.PrepareCommand(review_id=act.review_id, expected_revision=act.inventory_revision),
    )


def test_prepare_requires_complete_review_and_owner(db_session, scenario, storage,
                                                   storage_settings, media_settings):
    db = db_session
    complete_terms(db, scenario)
    submitted = prepare(db, scenario, storage, storage_settings, media_settings, submit=True)
    body = schemas.PrepareCommand(
        review_id=submitted.review_id, expected_revision=submitted.inventory_revision,
    )
    with pytest.raises(ActNotReadyError):
        service.prepare_move_in(db, scenario.owner.id, scenario.contract.id, body)
    with pytest.raises(PermissionDeniedError):
        service.prepare_move_in(db, scenario.tenant.id, scenario.contract.id, body)
    with pytest.raises(NotFoundError):
        service.prepare_move_in(db, scenario.outsider.id, scenario.contract.id, body)
    assert db.scalar(select(func.count()).select_from(ActRevision)) == 0


@pytest.mark.parametrize("missing", ["starts_on", "ends_on", "deposit_minor", "full_name"])
def test_prepare_rejects_missing_details(db_session, scenario, ready_act, missing):
    obj = scenario.owner if missing == "full_name" else scenario.contract
    setattr(obj, missing, None)
    db_session.commit()
    with pytest.raises(ActNotReadyError):
        _prepare(db_session, scenario, ready_act.act)
    assert db_session.scalar(select(func.count()).select_from(ActRevision)) == 1


def test_snapshot_contains_empty_room_and_disagreement(
    db_session, scenario, storage, storage_settings, media_settings, auth_settings,
):
    db = db_session
    complete_terms(db, scenario)
    # Пустая комната также должна попасть в подписываемый снимок.
    db.delete(scenario.other_item)
    db.commit()
    # Для пустой комнаты загружаем обязательное фото без создания предмета.
    from app.modules.inventory.enums import ItemCondition
    from app.modules.inventory.schemas import InventoryCommand
    from tests.media.helpers import make_upload_request

    scenario.item.condition = ItemCondition.GOOD
    db.commit()
    revision = scenario.inventory.revision
    for room_id in (scenario.room.id, scenario.other_room.id):
        photo = upload(db, make_upload_request(
            scenario.owner.id, Target(scenario.contract.id, TargetKind.ROOM, room_id),
            revision=revision,
        ), BytesIO(jpeg()), "image/jpeg", media_settings, storage_settings, lambda: storage)
        revision = photo.inventory_revision
    submitted = reviews.submit(db, scenario.owner.id, scenario.contract.id,
                               InventoryCommand(expected_revision=revision))
    dispute = ReviewUpload(
        scenario.tenant.id, Target(scenario.contract.id, TargetKind.ITEM, scenario.item.id),
        DisputeFields(review_id=submitted.review_id, expected_revision=submitted.inventory_revision,
                      client_upload_id=uuid4(), source="CAMERA", comment="Есть царапина"),
    )
    evidence = upload(db, dispute, BytesIO(jpeg()), "image/jpeg", media_settings,
                      storage_settings, lambda: storage)
    resolved = reviews.resolve(db, scenario.owner.id, scenario.contract.id, scenario.item.id,
                               ResolveCommand(review_id=submitted.review_id,
                                              expected_revision=evidence.inventory_revision,
                                              decision="KEEP_AS_IS", comment="Не согласен"))
    result = service.prepare_move_in(db, scenario.owner.id, scenario.contract.id,
                                     schemas.PrepareCommand(
                                         review_id=submitted.review_id,
                                         expected_revision=resolved.inventory_revision))
    snapshot = result.act.snapshot
    assert snapshot_digest(snapshot) == result.act.sha256
    assert len(snapshot["review"]["rooms_snapshot"]) == 2
    assert all(len(room["photos"]) == 1 for room in snapshot["review"]["rooms_snapshot"])
    item = snapshot["review"]["items"][0]
    assert item["review_status"] == "DISAGREEMENT"
    assert result.act.has_disagreements
    assert item["tenant"]["evidence"]["sha256"] == evidence.evidence.sha256
    assert item["owner"]["decision"] == "KEEP_AS_IS"
    assert "storage_key" not in str(snapshot)
    sign(db, scenario.owner.id, scenario.contract.id, result.act, auth_settings)
    signed = sign(db, scenario.tenant.id, scenario.contract.id, result.act, auth_settings)
    assert signed.act.display_status == "SIGNED_WITH_DISAGREEMENTS"
    assert signed.act.snapshot == snapshot


def test_prepare_reuses_snapshot_and_supersedes_stale_revision(db_session, scenario, ready_act,
                                                              auth_settings):
    db = db_session
    original = ready_act.act
    assert _prepare(db, scenario, original).act.id == original.id
    command = issue(db, scenario.owner.id, scenario.contract.id, original, auth_settings)
    scenario.property.address_line = "Новый адрес"
    db.commit()
    with pytest.raises(ActRevisionConflictError):
        sign(db, scenario.owner.id, scenario.contract.id, original, auth_settings, command)
    updated = _prepare(db, scenario, original).act
    assert updated.id != original.id and updated.revision_number == 2
    assert updated.sha256 != original.sha256
    assert db.get(ActRevision, original.id).state == "SUPERSEDED"
    assert db.get(SignatureChallenge, command.challenge_id).invalidated_at is not None
    history = service.list_acts(db, scenario.owner.id, scenario.contract.id, 1, 0)
    assert history.total == 2 and history.items[0].id == updated.id
    assert service.list_acts(db, scenario.owner.id, scenario.contract.id, 1, 10).items == []
    assert service.get_act(db, scenario.owner.id, scenario.contract.id, original.id).snapshot == (
        original.snapshot
    )


def test_first_signature_freezes_review_and_can_be_revoked(db_session, scenario, ready_act,
                                                          auth_settings):
    db = db_session
    act = ready_act.act
    result = sign(db, scenario.owner.id, scenario.contract.id, act, auth_settings)
    assert result.lifecycle_status == "DRAFT" and result.inventory_status == "IN_REVIEW"
    assert result.inventory_revision == act.inventory_revision
    assert len(result.act.signatures) == 1
    assert result.act.display_status == "AWAITING_SECOND_SIGNATURE"
    body = ReturnCommand(review_id=act.review_id, expected_revision=act.inventory_revision,
                         reason="Исправить опись")
    with pytest.raises(ActFrozenError):
        reviews.return_to_draft(db, scenario.owner.id, scenario.contract.id, body)
    assert not reviews.read_current(db, scenario.tenant.id, scenario.contract.id).allowed_actions
    db.rollback()
    revoke = schemas.RevisionCommand(expected_sha256=act.sha256)
    with pytest.raises(PermissionDeniedError):
        signing.revoke_first_signature(db, scenario.tenant.id, scenario.contract.id, act.id, revoke)
    pending = issue(db, scenario.tenant.id, scenario.contract.id, act, auth_settings)
    revoked = signing.revoke_first_signature(db, scenario.owner.id, scenario.contract.id,
                                             act.id, revoke)
    assert revoked.act.state == "SUPERSEDED" and revoked.act.signatures[0].revoked_at
    assert db.get(SignatureChallenge, pending.challenge_id).invalidated_at
    with pytest.raises(ActRevisionConflictError):
        sign(db, scenario.tenant.id, scenario.contract.id, act, auth_settings, pending)
    returned = reviews.return_to_draft(db, scenario.owner.id, scenario.contract.id, body)
    assert returned.inventory_revision == act.inventory_revision + 1
    assert scenario.inventory.status == "DRAFT"


def test_two_signatures_activate_and_preserve_original_snapshot(db_session, scenario, ready_act,
                                                               auth_settings):
    db = db_session
    act = ready_act.act
    sign(db, scenario.tenant.id, scenario.contract.id, act, auth_settings)
    # Разрешённое редактирование профиля не переписывает подписываемый снимок.
    scenario.owner.full_name = "Другое имя"
    db.commit()
    result = sign(db, scenario.owner.id, scenario.contract.id, act, auth_settings)
    assert result.inventory_status == "LOCKED" and result.lifecycle_status == "ACTIVE"
    assert result.inventory_revision == act.inventory_revision + 1
    assert result.act.state == "SIGNED" and result.act.signed_at
    assert result.act.display_status == "SIGNED"
    assert result.act.finalized_inventory_revision == result.inventory_revision
    assert result.act.snapshot == act.snapshot and result.act.sha256 == act.sha256
    assert {signature.role for signature in result.act.signatures} == {"OWNER", "TENANT"}
    assert scenario.inventory.locked_at == result.act.signed_at
    assert db.scalar(select(func.count()).select_from(ActSignature)) == 2
    with pytest.raises(ActRevisionConflictError):
        signing.revoke_first_signature(db, scenario.owner.id, scenario.contract.id, act.id,
                                       schemas.RevisionCommand(expected_sha256=act.sha256))
    with pytest.raises(ActRevisionConflictError):
        issue(db, scenario.owner.id, scenario.contract.id, act, auth_settings)
    with pytest.raises(NotFoundError):
        service.get_act(db, scenario.outsider.id, scenario.contract.id, act.id)
    with pytest.raises(NotFoundError):
        service.get_act(db, scenario.outsider.id, scenario.foreign_contract.id, act.id)


def test_wrong_actor_wrong_code_and_expiration_are_rejected(db_session, scenario, ready_act,
                                                          auth_settings):
    db = db_session
    act = ready_act.act
    body = issue(db, scenario.owner.id, scenario.contract.id, act, auth_settings)
    with pytest.raises(InvalidSignatureCodeError):
        sign(db, scenario.tenant.id, scenario.contract.id, act, auth_settings, body)
    bad = body.model_copy(update={"code": "000000" if body.code != "000000" else "111111"})
    for _ in range(auth_settings.otp_max_attempts):
        with pytest.raises(InvalidSignatureCodeError):
            sign(db, scenario.owner.id, scenario.contract.id, act, auth_settings, bad)
    challenge = db.get(SignatureChallenge, body.challenge_id)
    assert challenge.attempts_used == auth_settings.otp_max_attempts
    assert challenge.invalidated_at is not None and challenge.consumed_at is None
    with pytest.raises(InvalidSignatureCodeError):
        sign(db, scenario.owner.id, scenario.contract.id, act, auth_settings, body)
    tenant_body = issue(db, scenario.tenant.id, scenario.contract.id, act, auth_settings)
    expired = db.get(SignatureChallenge, tenant_body.challenge_id)
    now = datetime.now(UTC)
    expired.created_at = now - timedelta(minutes=10)
    expired.expires_at = now - timedelta(minutes=1)
    db.commit()
    with pytest.raises(InvalidSignatureCodeError):
        sign(db, scenario.tenant.id, scenario.contract.id, act, auth_settings, tenant_body)
    assert db.scalar(select(func.count()).select_from(ActSignature)) == 0


@pytest.mark.parametrize("outcome", [DeliveryOutcome.REJECTED, DeliveryOutcome.UNKNOWN])
def test_failed_delivery_does_not_authorize_signature(db_session, scenario, ready_act,
                                                       auth_settings, outcome):
    from app.core.exceptions import ServiceUnavailableError

    class Provider:
        name = "test"

        def send_code(self, phone, code, **kwargs):
            return DeliveryResult(outcome)

    act = ready_act.act
    with pytest.raises(ServiceUnavailableError):
        challenges.request_signature_code(db_session, scenario.owner.id, scenario.contract.id,
                                          act.id, schemas.RevisionCommand(
                                              expected_sha256=act.sha256),
                                          auth_settings, Provider(), IP)
    row = db_session.scalar(select(SignatureChallenge))
    assert row.delivery_status != "SENT" and row.consumed_at is None


def test_second_signature_rolls_back_if_another_contract_is_active(db_session, scenario, ready_act,
                                                                   auth_settings):
    db = db_session
    act = ready_act.act
    sign(db, scenario.owner.id, scenario.contract.id, act, auth_settings)
    command = issue(db, scenario.tenant.id, scenario.contract.id, act, auth_settings)
    scenario.foreign_contract.lifecycle_status = ContractStatus.ACTIVE
    scenario.foreign_contract.inventory.status = InventoryStatus.LOCKED
    scenario.foreign_contract.inventory.locked_at = datetime.now(UTC)
    db.commit()
    with pytest.raises(CurrentContractExistsError):
        sign(db, scenario.tenant.id, scenario.contract.id, act, auth_settings, command)
    assert db.get(SignatureChallenge, command.challenge_id).consumed_at is None
    assert db.get(ActRevision, act.id).state == "PREPARED"
    assert scenario.inventory.revision == act.inventory_revision
    assert scenario.contract.lifecycle_status == "DRAFT"
    assert db.scalar(select(func.count()).select_from(ActSignature)) == 1
    scenario.foreign_contract.lifecycle_status = ContractStatus.ARCHIVED
    scenario.foreign_contract.archived_at = datetime.now(UTC)
    db.commit()
    assert sign(db, scenario.tenant.id, scenario.contract.id, act, auth_settings,
                command).act.state == "SIGNED"


def test_failure_after_finalization_rolls_back_all_changes(db_session, scenario, ready_act,
                                                           auth_settings, monkeypatch):
    db = db_session
    act = ready_act.act
    sign(db, scenario.owner.id, scenario.contract.id, act, auth_settings)
    command = issue(db, scenario.tenant.id, scenario.contract.id, act, auth_settings)
    original = signing._finalize_move_in

    def fail(*args):
        original(*args)
        raise RuntimeError("test rollback")

    monkeypatch.setattr(signing, "_finalize_move_in", fail)
    with pytest.raises(RuntimeError, match="test rollback"):
        sign(db, scenario.tenant.id, scenario.contract.id, act, auth_settings, command)
    assert scenario.contract.lifecycle_status == "DRAFT"
    assert scenario.inventory.status == "IN_REVIEW"
    assert scenario.inventory.revision == act.inventory_revision
    assert db.get(SignatureChallenge, command.challenge_id).consumed_at is None
    assert db.scalar(select(func.count()).select_from(ActSignature)) == 1


def test_resend_invalidates_previous_code(db_session, scenario, ready_act, auth_settings):
    db = db_session
    act = ready_act.act
    first = issue(db, scenario.owner.id, scenario.contract.id, act, auth_settings)
    row = db.get(SignatureChallenge, first.challenge_id)
    row.created_at -= timedelta(seconds=auth_settings.otp_resend_seconds + 1)
    db.commit()
    second = issue(db, scenario.owner.id, scenario.contract.id, act, auth_settings)
    assert first.challenge_id != second.challenge_id and first.code != second.code
    assert db.get(SignatureChallenge, first.challenge_id).invalidated_at is not None
    with pytest.raises(InvalidSignatureCodeError):
        sign(db, scenario.owner.id, scenario.contract.id, act, auth_settings, first)
    result = sign(db, scenario.owner.id, scenario.contract.id, act, auth_settings, second)
    assert result.act.display_status == "AWAITING_SECOND_SIGNATURE"


def test_signing_requires_active_second_participant(db_session, scenario, ready_act, auth_settings):
    db = db_session
    act = ready_act.act
    command = issue(db, scenario.owner.id, scenario.contract.id, act, auth_settings)
    scenario.tenant.deactivated_at = datetime.now(UTC)
    db.commit()
    with pytest.raises(ActNotReadyError):
        sign(db, scenario.owner.id, scenario.contract.id, act, auth_settings, command)
    assert db.get(SignatureChallenge, command.challenge_id).consumed_at is None
    assert db.scalar(select(func.count()).select_from(ActSignature)) == 0
