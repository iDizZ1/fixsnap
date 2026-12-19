from fastapi import APIRouter

from app.api.health import router as health_router
from app.modules.acts.router import router as acts_router
from app.modules.auth.router import router as auth_router
from app.modules.checkout.router import router as checkout_router
from app.modules.contracts.router import router as contracts_router
from app.modules.documents.router import router as documents_router
from app.modules.inspections.router import router as inspections_router
from app.modules.inventory.router import router as inventory_router
from app.modules.invitations.router import router as invitations_router
from app.modules.maintenance.router import router as maintenance_router
from app.modules.media.router import router as media_router
from app.modules.notifications.router import router as notifications_router
from app.modules.properties.router import router as properties_router
from app.modules.reviews.router import router as reviews_router
from app.modules.users.router import router as users_router

api_router = APIRouter()
api_router.include_router(health_router)
api_router.include_router(auth_router)
api_router.include_router(users_router)
api_router.include_router(properties_router)
api_router.include_router(contracts_router)
api_router.include_router(inventory_router)
api_router.include_router(invitations_router)
api_router.include_router(media_router)
api_router.include_router(reviews_router)
api_router.include_router(acts_router)
api_router.include_router(maintenance_router)
api_router.include_router(inspections_router)

api_router.include_router(checkout_router)

api_router.include_router(documents_router)
api_router.include_router(notifications_router)
