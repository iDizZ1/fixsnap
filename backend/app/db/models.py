"""Импорт моделей предметной области для обнаружения Base.metadata в Alembic.

До реализации схемы БД модули содержат заготовки.
Сохраните эти импорты при добавлении классов моделей.
"""

from app.modules.auth import models as auth_models
from app.modules.contracts import models as contract_models
from app.modules.inventory import models as inventory_models
from app.modules.invitations import models as invitation_models
from app.modules.properties import models as property_models
from app.modules.users import models as user_models

__all__ = [
    "auth_models",
    "contract_models",
    "inventory_models",
    "invitation_models",
    "property_models",
    "user_models",
]
