"""Отправка и смена поколений без удаления исторических материалов."""

from app.core.exceptions import NotFoundError
from app.modules.checkout.config import settings
from app.modules.checkout.state import NotReady, lookup, require
from app.modules.media.enums import WriteOutcome
from app.modules.media.exceptions import MediaQuotaError
from app.modules.media.repository import get_journal_for_photo
from app.modules.media.service import queue_cleanup


def change(state, action, body, task_id, media_id):
    obj = state.obj
    payload = body.model_dump(mode="json")
    if action == "DELETE":
        photo = lookup(state.photos, media_id)
        if photo.task_id != task_id or photo.finding_id or (
            not photo.sealed_at and photo.uploaded_by_user_id != state.actor
        ):
            raise NotFoundError()
    if action == "RETAKE":
        tasks = [lookup(state.tasks, key) for key in body.task_ids]
    state.check(body.expected_version)
    require(state.lifecycle == "CHECKOUT")
    if action == "DELETE":
        require(obj.status == "CAPTURING" and not photo.sealed_at
                and state.current.get(task_id) == photo)
        entry = get_journal_for_photo(state.db, photo)
        state.db.delete(photo)
        queue_cleanup(state.db, entry, WriteOutcome.CONFIRMED)
        payload = dict(task_id=str(task_id))
    elif action == "SUBMIT":
        require(obj.status == "CAPTURING")
        if not state.tasks or len(state.tasks) != len(state.current):
            raise NotReady()
        from app.modules.checkout.view import verify_photos

        verify_photos(state)
        for photo in state.current.values():
            photo.sealed_at = photo.sealed_at or state.now
        obj.submission_number += 1
        obj.last_submitted_at = state.now
        obj.status = "IN_REVIEW"
        payload = dict(photo_ids=[str(p.id) for p in state.current.values()],
                       submission_number=obj.submission_number)
    else:
        require(obj.status == "IN_REVIEW")
        for task in tasks:
            if task.capture_generation >= settings().max_sealed_photos_per_task:
                raise MediaQuotaError()
            photo = state.current[task.id]
            require(photo.sealed_at)
            photo.superseded_at = state.now
            task.capture_generation += 1
            task.owner_review = task.tenant_review = None
        for finding in state.findings.values():
            if finding.task_id in body.task_ids:
                finding.state = "SUPERSEDED"
    state.record(action, payload)
