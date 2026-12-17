"""Состав осмотра определяется только подписанной редакцией заселения."""

from datetime import date, timedelta
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import and_, select

from app.core.exceptions import BusinessValidationError, NotFoundError, ServiceUnavailableError
from app.modules.acts.models import Act, ActRevision, ActSignature
from app.modules.acts.security import snapshot_digest
from app.modules.contracts.models import ContractParticipant
from app.modules.inspections.config import settings
from app.modules.inspections.exceptions import Quota
from app.modules.inspections.models import Inspection, InspectionRoom, InspectionTask
from app.modules.inventory.models import InventoryItem, InventoryRoom
from app.modules.media.models import MediaFile, MediaUpload
from app.modules.reviews.models import ItemReview, ReviewEvidence
from app.modules.users.models import User


def require(value):
    if not value:
        raise ServiceUnavailableError("Нарушена целостность исходного акта")


def signed(db, inventory):
    revision = db.scalar(
        select(ActRevision).join(Act, Act.id == ActRevision.act_id)
        .where(Act.contract_id == inventory.contract_id, Act.kind == "MOVE_IN",
               ActRevision.state == "SIGNED",
               ActRevision.finalized_inventory_revision == inventory.revision)
        .execution_options(populate_existing=True),
    )
    require(revision)
    snapshot = revision.snapshot
    require(snapshot_digest(snapshot) == revision.sha256 and snapshot.get("schema_version") == 1
            and snapshot.get("kind") == "MOVE_IN"
            and snapshot["contract"]["id"] == str(inventory.contract_id)
            and snapshot["inventory_id"] == str(inventory.id)
            and snapshot["inventory_revision"] == revision.inventory_revision)
    people = dict(db.execute(
        select(ActSignature.role, ActSignature.user_id)
        .join(ContractParticipant, and_(
            ContractParticipant.contract_id == inventory.contract_id,
            ContractParticipant.role == ActSignature.role,
            ContractParticipant.user_id == ActSignature.user_id,
        )).join(User, User.id == ActSignature.user_id)
        .where(ActSignature.revision_id == revision.id, ActSignature.revoked_at.is_(None),
               User.deactivated_at.is_(None)),
    ).all())
    require(set(people) == {"OWNER", "TENANT"})
    return revision, people


def _photos(db, revision, inventory):
    files = {}
    for photo, entry in db.execute(
        select(MediaFile, MediaUpload).join(MediaUpload, MediaUpload.media_id == MediaFile.id)
        .where(MediaUpload.contract_id == inventory.contract_id),
    ):
        files[photo.id] = (photo, entry, photo.inventory_item_id or photo.inventory_room_id,
                           "ORIGINAL")
    for photo, entry, item in db.execute(
        select(ReviewEvidence, MediaUpload, ItemReview.item_id)
        .join_from(ReviewEvidence, MediaUpload, MediaUpload.media_id == ReviewEvidence.id)
        .join_from(ReviewEvidence, ItemReview, ItemReview.id == ReviewEvidence.item_review_id)
        .where(ReviewEvidence.review_id == revision.review_id,
               MediaUpload.contract_id == inventory.contract_id),
    ):
        files[photo.id] = (photo, entry, item, "REVIEW_EVIDENCE")
    return files


def _references(files, candidates, target, seen):
    for meta, kind in candidates:
        key = UUID(meta["id"])
        photo, entry, owner, source = files[key]
        require(owner == target and kind == source and entry.state == "READY"
                and photo.source == meta["source"] and photo.content_type == meta["content_type"]
                and photo.sha256 == meta["sha256"] == entry.expected_sha256
                and entry.reserved_size_bytes == photo.size_bytes
                and photo.storage_key == entry.storage_key)
        if kind == "ORIGINAL":
            require(entry.context == "ORIGINAL" and entry.target_id == target)
        else:
            require(entry.review_id == photo.review_id)
            require(entry.context == photo.context)
        if key in seen:
            require(seen[key] == target)
            continue
        seen[key] = target
        if photo.source != "CAMERA":
            continue
        path = "media" if kind == "ORIGINAL" else "review-evidence"
        yield dict(
            source="CAMERA", uploaded_by_user_id=str(photo.uploaded_by_user_id),
            id=str(key), kind=kind, sha256=photo.sha256, content_type=photo.content_type,
            width=photo.width, height=photo.height, angle_key=photo.angle_key,
            content_path=f"/api/v1/{path}/{key}/content",
        )


def _build(db, inventory, actor, body, now):
    revision, people = signed(db, inventory)
    snapshot = revision.snapshot
    zone = snapshot["property"]["timezone"]
    today = now.astimezone(ZoneInfo(zone)).date()
    end = date.fromisoformat(snapshot["contract"]["ends_on"])
    due = body.due_on or min(end, today + timedelta(days=settings().default_due_days))
    if not today <= due <= end:
        raise BusinessValidationError("Срок осмотра вне периода аренды")
    if len(body.room_ids) > settings().max_rooms:
        raise Quota()
    inspection = Inspection(
        id=uuid4(), contract_id=inventory.contract_id, inventory_id=inventory.id,
        requested_by_user_id=actor, assigned_to_user_id=people["TENANT"],
        move_in_revision_id=revision.id, move_in_sha256=revision.sha256, comment=body.comment,
        status="REQUESTED", version=1, submission_number=0, requested_at=now,
        due_on=due, deadline_timezone=zone,
    )
    tasks, rows = [], []
    selected = set(body.room_ids)
    for index, rid, info, iid, target, ref in capture_targets(db, inventory, revision, selected):
        if len(rows) == index:
            rows.append(InspectionRoom(
                id=uuid4(), inspection_id=inspection.id, inventory_room_id=rid,
                room_snapshot=info, sort_order=index,
            ))
        row = rows[index]
        if len(tasks) >= settings().max_tasks:
            raise Quota()
        task = InspectionTask(
            id=uuid4(), inspection_id=inspection.id, inspection_room_id=row.id,
            inventory_item_id=iid, target_snapshot=target, sort_order=len(tasks),
            kind="REFERENCE" if ref else "NO_BASELINE", baseline_photo_snapshot=ref,
        )
        if ref:
            task.angle_key = ref["angle_key"]
            task.baseline_sha256 = ref["sha256"]
            if ref["kind"] == "ORIGINAL":
                task.original_media_id = UUID(ref["id"])
            else:
                task.review_evidence_id = UUID(ref["id"])
        tasks.append(task)
    db.add(inspection)
    db.flush()
    db.add_all(rows)
    db.flush()
    db.add_all(tasks)
    db.flush()
    return inspection


def build(db, inventory, actor, body, now):
    try:
        return _build(db, inventory, actor, body, now)
    except (KeyError, TypeError, ValueError, AttributeError, ZoneInfoNotFoundError):
        raise ServiceUnavailableError("Не удалось проверить исходный акт") from None


def capture_targets(db, inventory, revision, selected):
    """Исходные ракурсы для авторизованной операции без изменения описи."""
    review = revision.snapshot["review"]

    rooms = [r for r in review["rooms_snapshot"] if UUID(r["room_id"]) in selected]
    if len(rooms) != len(selected):
        raise NotFoundError()
    require(set(db.scalars(select(InventoryRoom.id).where(
        InventoryRoom.inventory_id == inventory.id, InventoryRoom.id.in_(selected),
    ))) == selected)
    items = dict(db.execute(select(InventoryItem.id, InventoryItem.room_id).where(
        InventoryItem.inventory_id == inventory.id,
    )).all())
    files = _photos(db, revision, inventory)
    seen = {}
    for index, room in enumerate(rooms):
        rid = UUID(room["room_id"])
        info = {k: room[k] for k in ("room_id", "name", "kind", "sort_order")}
        targets = [(None, info, [(p, "ORIGINAL") for p in room["photos"]])]
        for item in review["items"]:
            if item["room_id"] != room["room_id"]:
                continue
            iid = UUID(item["item_id"])
            require(items[iid] == rid)
            result = item["result"]
            keys = ("item_id", "room_id", "review_status", "item_review_id")
            target = {k: item[k] for k in keys}
            target.update({k: result.get(k) for k in ("name", "category", "condition")})
            originals = (item["baseline"] or {}).get("photos", []) + result.get("photos", [])
            candidates = [(p, "ORIGINAL") for p in originals]
            evidence = (item["tenant"] or {}).get("evidence")
            if evidence:
                require(evidence["item_review_id"] == item["item_review_id"])
                candidates.append((evidence, "REVIEW_EVIDENCE"))
            targets.append((iid, target, candidates))
        for iid, target, candidates in targets:
            refs = list(_references(files, candidates, iid or rid, seen))
            require(iid or refs)
            for ref in refs or [None]:
                yield index, rid, info, iid, target, ref
