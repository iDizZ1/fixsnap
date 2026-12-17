from datetime import timedelta
from io import BytesIO
from uuid import uuid4
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import func, select

from app.core.exceptions import BusinessValidationError
from app.modules.acts import schemas as acts
from app.modules.acts.service import prepare_move_in
from app.modules.inspections import repository, schemas, service
from app.modules.media.enums import TargetKind
from app.modules.media.repository import Target
from app.modules.media.service import upload
from app.modules.reviews import service as reviews
from app.modules.reviews.evidence import ReviewUpload
from app.modules.reviews.schemas import AdditionFields, DisputeFields, ResolveCommand
from tests.acts.helpers import complete_terms, sign
from tests.inventory.helpers import make_scenario
from tests.media.helpers import jpeg


def test_empty_room_dispute_and_addition(db_session, assets, auth_settings):
    db = db_session
    storage, storage_settings, media_settings = assets
    scenario = make_scenario(db)
    complete_terms(db, scenario)
    today = db.scalar(select(func.clock_timestamp())).date()
    scenario.contract.starts_on = today - timedelta(days=3)
    scenario.contract.ends_on = today + timedelta(days=2)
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
    owner, tenant, cid = scenario.owner.id, scenario.tenant.id, scenario.contract.id
    revision = submitted.inventory_revision
    for kind, target, model, fields, decision in (
        (TargetKind.ITEM, scenario.item.id, DisputeFields, dict(comment="Царапина"), "KEEP_AS_IS"),
        (TargetKind.ROOM, scenario.room.id, AdditionFields,
         dict(name="Стул", condition="GOOD"), "ACCEPT_CHANGE"),
    ):
        cmd = ReviewUpload(tenant, Target(cid, kind, target), model(
            review_id=submitted.review_id, expected_revision=revision, source="CAMERA",
            client_upload_id=uuid4(), **fields,
        ))
        result = upload(db, cmd, BytesIO(jpeg()), "image/jpeg", media_settings,
                        storage_settings, lambda: storage)
        resolved = reviews.resolve(db, owner, cid, result.item_id, ResolveCommand(
            review_id=submitted.review_id, expected_revision=result.inventory_revision,
            decision=decision, comment="Проверено",
        ))
        revision = resolved.inventory_revision
    act = prepare_move_in(db, owner, cid, acts.PrepareCommand(
        review_id=submitted.review_id, expected_revision=revision,
    )).act
    for actor in (owner, tenant):
        sign(db, actor, cid, act, auth_settings)
    rooms = [scenario.other_room.id, scenario.room.id]
    end = scenario.contract.ends_on
    with pytest.raises(BusinessValidationError):
        late = schemas.Create(room_ids=rooms, due_on=end + timedelta(days=1))
        service.create(db, owner, cid, late)
    card = service.create(db, owner, cid, schemas.Create(room_ids=rooms))
    assert card.due_on == end
    assert card.requested_at.astimezone(ZoneInfo(card.deadline_timezone)).date() <= end
    view = repository.View(db, repository.get(db, tenant, cid, card.id), tenant)
    assert len(view.tasks) == 4
    items = {t.inventory_item_id: t for t in view.tasks.values() if t.inventory_item_id}
    assert items[scenario.item.id].target_snapshot["review_status"] == "DISAGREEMENT"
    assert items[result.item_id].review_evidence_id == result.evidence.id
    assert all(t.baseline_photo_snapshot["kind"] == "REVIEW_EVIDENCE" for t in items.values())
