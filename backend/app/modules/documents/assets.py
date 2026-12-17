"""Разрешение ссылок строго по схеме подписанного акта."""

from dataclasses import dataclass
from uuid import UUID

from PIL import Image
from sqlalchemy import select

from app.integrations.storage.base import copy_limited
from app.integrations.storage.config import get_storage_settings
from app.modules.checkout.models import CheckoutPhoto
from app.modules.documents.exceptions import GenerationError
from app.modules.inspections.models import InspectionPhoto
from app.modules.media.models import MediaFile, MediaUpload
from app.modules.reviews.models import ReviewEvidence


@dataclass(frozen=True)
class Reference:
    model: type
    metadata: dict
    links: dict
    label: str


def baseline_ref(p, pair):
    if p["kind"] == "REVIEW_EVIDENCE":
        link = {"item_review_id": pair["target_snapshot"]["item_review_id"]}
        return Reference(ReviewEvidence, p, link, "Доказательство при заезде")
    target = "inventory_item_id" if pair["item_id"] else "inventory_room_id"
    return Reference(MediaFile, p, {target: pair["item_id"] or pair["room_id"]},
                     "Состояние при заезде")


def checkout_refs(data):
    for pair in data["pairs"]:
        link = {"checkout_id": data["checkout"]["id"], "task_id": pair["id"]}
        label = "Задание " + pair["id"]
        yield Reference(CheckoutPhoto, pair["photo"], {**link, "finding_id": None}, label)
        if pair["reference_photo"]:
            yield baseline_ref(pair["reference_photo"], pair)
        for finding in pair["findings"]:
            for p in finding["evidence"]:
                yield Reference(CheckoutPhoto, p, {**link, "finding_id": finding["id"]},
                                "Замечание " + finding["id"])
        for history in pair["inspections"]:
            past = history["pair"]
            if past["baseline_photo"]:
                yield baseline_ref(past["baseline_photo"], past)
            yield Reference(InspectionPhoto, past["current_photo"], {"task_id": past["task_id"]},
                            "Промежуточный осмотр " + past["task_id"])
        item = pair["target_snapshot"].get("item")
        if item:
            for block in ("baseline", "result"):
                for p in (item[block] or {}).get("photos", []):
                    yield Reference(MediaFile, p, {"inventory_item_id": pair["item_id"]}, label)
            proof = (item["tenant"] or {}).get("evidence")
            if proof:
                yield Reference(ReviewEvidence, proof, {"item_review_id": item["item_review_id"]},
                                label)


def references(data):
    if data["kind"] == "MOVE_OUT":
        yield from checkout_refs(data)
        return
    review = data["review"]
    for room in review["rooms_snapshot"]:
        for p in room["photos"]:
            yield Reference(MediaFile, p, {"inventory_room_id": room["room_id"]},
                            "Комната " + room["name"])
    for item in review["items"]:
        for field, target, key in (
            ("room_snapshot", "inventory_room_id", "room_id"),
            ("baseline", "inventory_item_id", "item_id"),
            ("result", "inventory_item_id", "item_id"),
        ):
            for p in (item[field] or {}).get("photos", []):
                yield Reference(MediaFile, p, {target: item[key]}, "Позиция " + item["item_id"])
        evidence = (item["tenant"] or {}).get("evidence")
        if evidence:
            yield Reference(ReviewEvidence, evidence, {
                "review_id": review["review_id"], "item_review_id": item["item_review_id"],
            }, "Доказательство арендатора " + item["item_id"])


def resolve(db, data, contract_id):
    refs = list(references(data))
    records = {}
    for model in {ref.model for ref in refs}:
        ids = {UUID(r.metadata["id"]) for r in refs if r.model is model}
        for photo, upload in db.execute(
            select(model, MediaUpload).join(MediaUpload, MediaUpload.media_id == model.id)
            .where(model.id.in_(ids), MediaUpload.contract_id == contract_id,
                   MediaUpload.state == "READY")
        ):
            records[model, str(photo.id)] = photo, upload
    result = {}
    for ref in refs:
        p = ref.metadata
        key = ref.model, p["id"]
        if key not in records:
            raise GenerationError("ASSET_MISSING")
        row, upload = records[key]
        if (any(getattr(row, k) != (UUID(v) if v else None) for k, v in ref.links.items())
                or row.sha256 != p["sha256"] or row.content_type != p["content_type"]
                or upload.expected_sha256 != row.sha256 or upload.storage_key != row.storage_key
                or row.size_bytes != upload.reserved_size_bytes):
            raise GenerationError("ASSET_MISMATCH")
        result.setdefault(key, (row.storage_key, p, []))[2].append(ref.label)
    return list(result.values())


def prepare(storage, records, directory, remaining):
    limits = get_storage_settings()
    assets = []
    for index, (key, meta, labels) in enumerate(records):
        path = directory / f"photo-{index}"
        if remaining <= 0:
            raise GenerationError("SOURCE_LIMIT")
        with storage.open(key) as src, path.open("wb") as dst:
            size, digest = copy_limited(src, dst, min(remaining, limits.image_max_bytes))
        remaining -= size
        if digest != meta["sha256"]:
            raise GenerationError("ASSET_MISMATCH")
        with Image.open(path) as image:
            if (image.width > limits.image_max_width or image.height > limits.image_max_height
                    or image.width * image.height > limits.image_max_pixels
                    or image.get_format_mimetype() != meta["content_type"]):
                raise GenerationError("INVALID_IMAGE")
            image.load()
            image.thumbnail((1400, 1400))
            image.convert("RGB").save(path.with_suffix(".jpg"), "JPEG", quality=88)
        assets.append((path.with_suffix(".jpg"), meta, labels))
    return assets
