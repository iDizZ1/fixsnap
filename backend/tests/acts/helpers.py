from datetime import UTC, date, datetime

from app.integrations.otp.fake import FakeOtpProvider
from app.modules.acts import challenges, schemas, service, signing
from app.modules.auth.sessions import create_session
from app.modules.reviews import service as reviews
from app.modules.reviews.schemas import RoundCommand
from tests.reviews.helpers import prepare

IP = "192.0.2.10"


def complete_terms(db, scenario):
    scenario.contract.starts_on = date(2026, 12, 12)
    scenario.contract.ends_on = date(2027, 12, 12)
    scenario.contract.deposit_minor = 5_000_000
    scenario.owner.full_name = "Тестовый Владелец"
    scenario.tenant.full_name = "Тестовый Арендатор"
    db.commit()


def prepare_ready_act(db, scenario, storage, storage_settings, media_settings):
    complete_terms(db, scenario)
    submitted = prepare(db, scenario, storage, storage_settings, media_settings, submit=True)
    revision = submitted.inventory_revision
    for item in (scenario.item, scenario.other_item):
        confirmed = reviews.confirm(
            db, scenario.tenant.id, scenario.contract.id, item.id,
            RoundCommand(review_id=submitted.review_id, expected_revision=revision),
        )
        revision = confirmed.inventory_revision
    return service.prepare_move_in(
        db, scenario.owner.id, scenario.contract.id,
        schemas.PrepareCommand(review_id=submitted.review_id, expected_revision=revision),
    )


def issue(db, actor_id, contract_id, act, settings, provider=None):
    fake = provider if provider is not None else FakeOtpProvider()
    response = challenges.request_signature_code(
        db, actor_id, contract_id, act.id, schemas.RevisionCommand(expected_sha256=act.sha256),
        settings, fake, IP,
    )
    return schemas.SignCommand(
        challenge_id=response.challenge_id, expected_sha256=act.sha256,
        code=fake.last_code, accepted=True,
    )


def sign(db, actor_id, contract_id, act, settings, command=None):
    body = command if command is not None else issue(db, actor_id, contract_id, act, settings)
    return signing.sign_act(db, actor_id, contract_id, act.id, body, settings, IP)


def headers_for(db, settings, actor_id):
    tokens = create_session(db, settings, actor_id, now=datetime.now(UTC))
    db.commit()
    return {"Authorization": f"Bearer {tokens.access_token}"}
