from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.http import AuthRoute
from app.modules.users.models import User
from app.modules.users.schemas import Profile, ProfileUpdate
from app.modules.users.service import update_profile

router = APIRouter(prefix="/users", tags=["users"], route_class=AuthRoute)
CurrentUser = Annotated[User, Depends(get_current_user)]


@router.get("/me", response_model=Profile)
def get_me(actor: CurrentUser) -> User:
    return actor


@router.patch("/me", response_model=Profile)
def patch_me(
    body: ProfileUpdate, actor: CurrentUser, db: Annotated[Session, Depends(get_db)],
) -> User:
    return update_profile(db, actor, body)
