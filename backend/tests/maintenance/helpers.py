from io import BytesIO
from uuid import uuid4

from app.modules.maintenance import schemas as dto
from app.modules.maintenance import service
from app.modules.maintenance.evidence import MaintenanceUpload, PhotoFields
from app.modules.media.enums import TargetKind
from app.modules.media.repository import Target
from app.modules.media.service import upload
from tests.media.helpers import jpeg


def draft(db, scenario, urgent=False):
    return service.create(db, scenario.tenant.id, scenario.contract.id, dto.CreateDraft(
        inventory_item_id=scenario.item.id, description="Не работает", is_urgent=urgent,
        reported_condition="NOT_WORKING",
    ))


def operation(ticket, phase="BEFORE", *, actor=None, client=None):
    return MaintenanceUpload(
        actor or ticket.created_by_user_id,
        Target(ticket.contract_id, TargetKind.ITEM, ticket.inventory_item_id),
        ticket.id, ticket.move_in_revision_id, PhotoFields(
            client_upload_id=client or uuid4(), expected_version=ticket.version,
            phase=phase, source="CAMERA",
        ),
    )


def attach(db, command, assets, color="green"):
    storage, storage_settings, media_settings = assets
    return upload(db, command, BytesIO(jpeg(color)), "image/jpeg",
                  media_settings, storage_settings, lambda: storage)


def args(ticket, actor=None):
    return actor or ticket.created_by_user_id, ticket.contract_id, ticket.id
