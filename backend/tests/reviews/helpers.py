from io import BytesIO
from uuid import uuid4

from app.modules.inventory.enums import ItemCondition
from app.modules.inventory.schemas import InventoryCommand
from app.modules.media.enums import TargetKind
from app.modules.media.repository import Target
from app.modules.media.service import upload
from app.modules.reviews import service
from tests.media.helpers import jpeg, make_upload_request


def prepare(db, scenario, storage, storage_settings, media_settings, *, submit=False):
    scenario.item.condition = ItemCondition.GOOD
    scenario.other_item.condition = ItemCondition.WORN
    db.commit()
    owner_id, contract_id = scenario.owner.id, scenario.contract.id
    revision = scenario.inventory.revision
    for room_id in (scenario.room.id, scenario.other_room.id):
        request = make_upload_request(
            owner_id, Target(contract_id, TargetKind.ROOM, room_id), revision=revision,
        )
        photo = upload(
            db, request, BytesIO(jpeg()), "image/jpeg",
            media_settings, storage_settings, lambda: storage,
        )
        revision = photo.inventory_revision
    if submit:
        return service.submit(
            db, owner_id, contract_id, InventoryCommand(expected_revision=revision),
        )
    return revision


def form(review_id, revision, **fields):
    return {
        "review_id": str(review_id), "expected_revision": str(revision),
        "client_upload_id": str(uuid4()), "source": "CAMERA", **fields,
    }


def upload_form(client, url, headers, data, *, bytes_=None, mime="image/jpeg"):
    return client.post(
        url, headers=headers, data=data,
        files={"file": ("photo.jpg", bytes_ if bytes_ is not None else jpeg(), mime)},
    )
