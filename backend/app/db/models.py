"""Импорт моделей предметной области для обнаружения Base.metadata в Alembic.

Импортируем все модули до настройки связей ORM и запуска миграций.
"""

from app.modules.acts import models as act_models
from app.modules.auth import models as auth_models
from app.modules.checkout import models as checkout_models
from app.modules.contracts import models as contract_models
from app.modules.documents import models as document_models
from app.modules.inspections import models as inspection_models
from app.modules.inventory import models as inventory_models
from app.modules.invitations import models as invitation_models
from app.modules.maintenance import models as maintenance_models
from app.modules.media import models as media_models
from app.modules.notifications import models as notification_models
from app.modules.properties import models as property_models
from app.modules.reviews import models as review_models
from app.modules.users import models as user_models

__all__ = [
    "act_models",
    "auth_models",
    "checkout_models",
    "contract_models",
    "document_models",
    "inspection_models",
    "inventory_models",
    "invitation_models",
    "maintenance_models",
    "media_models",
    "notification_models",
    "property_models",
    "review_models",
    "user_models",
]
