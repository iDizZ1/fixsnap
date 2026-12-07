from datetime import datetime

from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.modules.auth.errors import AuthError
from app.modules.users.models import User
from app.modules.users.schemas import ProfileUpdate


def get_or_create_verified_user(
    db: Session, phone_e164: str, verified_at: datetime,
) -> tuple[User, bool]:
    new_user = db.scalar(
        insert(User)
        .values(phone_e164=phone_e164, phone_verified_at=verified_at)
        .on_conflict_do_nothing(index_elements=[User.phone_e164])
        .returning(User),
    )
    if new_user is not None:
        return new_user, True
    user = db.scalars(
        select(User)
        .where(User.phone_e164 == phone_e164)
        .with_for_update()
        .execution_options(populate_existing=True),
    ).one()
    user.phone_verified_at = max(user.phone_verified_at, verified_at)
    return user, False


def update_profile(db: Session, actor: User, profile: ProfileUpdate) -> User:
    changes = profile.model_dump(exclude_unset=True)
    if not changes:
        return actor
    updated = db.scalar(
        update(User)
        .where(User.id == actor.id, User.deactivated_at.is_(None))
        .values(**changes)
        .returning(User)
        .execution_options(populate_existing=True),
    )
    if updated is None:
        raise AuthError("UNAUTHORIZED")
    db.commit()
    return updated
