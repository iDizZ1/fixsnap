"""Оценки принадлежат отправленным кадрам и сохраняются при пересъёмке."""

from sqlalchemy import delete

from app.core.exceptions import BusinessValidationError, InvalidStateError, NotFoundError
from app.modules.inspections.exceptions import Quota
from app.modules.inspections.models import InspectionFinding


def assess(db, view, task, body):
    photo = view.current[task.id]
    if photo.id != body.photo_id:
        if not any(p.id == body.photo_id for p in view.previous[task.id]):
            raise NotFoundError()
        raise InvalidStateError()
    if not photo.sealed_at:
        raise InvalidStateError()
    if (task.kind == "NO_BASELINE") != (body.comparison_status == "CURRENT_ONLY"):
        raise BusinessValidationError("Оценка не соответствует виду задания")
    repairs = {r["id"] for r in view.repairs[task.inventory_item_id]}
    for finding in body.findings:
        if finding.maintenance_observation_id and finding.maintenance_observation_id not in repairs:
            raise NotFoundError()
    db.execute(delete(InspectionFinding).where(InspectionFinding.photo_id == photo.id))
    photo.comparison_status = body.comparison_status
    photo.assessed_by_user_id = view.actor
    photo.assessed_at = view.now
    photo.assessment_note = body.note
    for index, finding in enumerate(body.findings):
        db.add(InspectionFinding(
            inspection_id=view.obj.id, photo_id=photo.id, sort_order=index,
            created_by_user_id=view.actor, **finding.model_dump(),
        ))


def retake(view, body):
    photos = []
    for key in body.task_ids:
        task = view.task(key)
        if "RETAKE" not in view.actions(task):
            raise Quota()
        photo = view.current[key]
        if not photo.sealed_at:
            raise InvalidStateError()
        photo.superseded_at = view.now
        photos.append(str(photo.id))
    view.obj.status = "IN_PROGRESS"
    return dict(task_ids=list(map(str, body.task_ids)), photo_ids=photos, reason=body.reason)
