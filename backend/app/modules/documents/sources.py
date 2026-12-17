"""Фиксация данных подписанной редакции в транзакции вызывающей стороны."""

import json
from uuid import uuid4

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert

from app.modules.acts.models import Act, ActRevision, ActSignature
from app.modules.acts.security import canonical_bytes, snapshot_digest
from app.modules.documents.exceptions import InvalidTemplate, Unsigned
from app.modules.documents.models import ActDocument
from app.modules.documents.templates import TEMPLATES


def manifest(db, revision, act, document_id, issued_at, version):
    data = revision.snapshot
    if (not isinstance(data, dict) or revision.state != "SIGNED" or not revision.signed_at
            or revision.kind != act.kind or data.get("kind") != act.kind
            or data.get("schema_version") != 1
            or not isinstance(data.get("contract"), dict)
            or data["contract"].get("id") != str(act.contract_id)
            or snapshot_digest(data) != revision.sha256):
        raise Unsigned()
    if act.kind == "MOVE_IN":
        if (not isinstance(data.get("review"), dict)
                or data["review"].get("review_id") != str(revision.review_id)):
            raise Unsigned()
    elif (not isinstance(data.get("checkout"), dict)
          or data["checkout"].get("id") != str(revision.checkout_id)
          or data["checkout"].get("contract_id") != str(act.contract_id)
          or data.get("settlement_policy_version") != 1):
        raise Unsigned()
    signatures = db.scalars(select(ActSignature).where(
        ActSignature.revision_id == revision.id, ActSignature.revoked_at.is_(None),
    ).order_by(ActSignature.role)).all()
    people = data.get("participants", [])
    if (not isinstance(people, list) or not all(isinstance(p, dict) for p in people)
            or len(people) != 2 or len(signatures) != 2
            or {s.role for s in signatures} != {"OWNER", "TENANT"}
            or len({s.user_id for s in signatures}) != 2
            or {(s.role, str(s.user_id)) for s in signatures}
            != {(p.get("role"), p.get("user_id")) for p in people}):
        raise Unsigned()
    if version not in TEMPLATES or TEMPLATES[version][0] != act.kind:
        raise InvalidTemplate()
    return json.loads(canonical_bytes(dict(
        schema_version=1, act_id=act.id, act_revision_id=revision.id,
        contract_id=act.contract_id, kind=act.kind, revision_number=revision.revision_number,
        snapshot_version=1, source_snapshot_sha256=revision.sha256, signed_at=revision.signed_at,
        signatures=[dict(signature_id=s.id, user_id=s.user_id, role=s.role,
                         signed_at=s.signed_at) for s in signatures],
        document_id=document_id, template_version=version,
        template_fingerprint=TEMPLATES[version][1], locale="ru-RU", issued_at=issued_at,
    )))


def checked_snapshot(db, doc):
    rev = db.get(ActRevision, doc.act_revision_id)
    current = manifest(db, rev, db.get(Act, rev.act_id), doc.id, doc.created_at,
                       doc.template_version)
    if (current != doc.render_manifest or snapshot_digest(current) != doc.render_manifest_sha256
            or rev.sha256 != doc.source_snapshot_sha256
            or current["template_fingerprint"] != doc.template_fingerprint):
        raise Unsigned()
    return rev.snapshot


def enqueue_signed_act(db, revision_id, version=None, *, dry_run=False):
    rev = db.get(ActRevision, revision_id, with_for_update=True)
    act = db.get(Act, rev.act_id)
    if version is None:
        version = act.kind.lower().replace("_", "-") + "-v1"
    uid, now = uuid4(), db.scalar(select(func.clock_timestamp()))
    data = manifest(db, rev, act, uid, now, version)
    key = dict(act_revision_id=revision_id, template_version=version, locale="ru-RU")
    if dry_run:
        return db.scalar(select(ActDocument.id).filter_by(**key))
    db.execute(insert(ActDocument).values(
        **key, id=uid, created_at=now, available_at=now, state="QUEUED",
        template_fingerprint=data["template_fingerprint"], source_snapshot_sha256=rev.sha256,
        render_manifest=data, render_manifest_sha256=snapshot_digest(data),
    ).on_conflict_do_nothing(index_elements=list(key)))
    return db.scalar(select(ActDocument).filter_by(**key))
