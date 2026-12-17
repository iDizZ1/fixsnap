from io import BytesIO
from uuid import uuid4

from app.modules.inspections import evidence, schemas
from app.modules.media.service import upload
from tests.media.helpers import jpeg


def command(db, card, task_id):
    fields = schemas.Capture(
        client_upload_id=uuid4(), source="CAMERA", expected_version=card.version,
    )
    actor = card.assigned_to_user_id
    target = evidence.read_target(db, actor, card.contract_id, card.id, task_id)
    return evidence.InspectionUpload(actor, target, card.id, task_id, fields)


def attach(db, cmd, assets, color="green"):
    storage, config, media = assets
    return upload(db, cmd, BytesIO(jpeg(color)), "image/jpeg", media, config, lambda: storage)
