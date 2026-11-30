from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.config import settings
from app.routers.auth import router as auth_router
from app.routers.parcels import router as parcels_router
from app.routers.scheduling import router as scheduling_router
from app.routers.delivery import router as delivery_router
from app.routers.notifications import router as notifications_router
from app.routers.phone_verification import router as phone_verification_router
from app.routers.operations import router as operations_router
from app.routers.analytics import router as analytics_router
from app.routers.serviceability import public_router as serviceability_router, operations_router as service_areas_router
from app.routers.health import router as health_router
from app.routers.notification_operations import router as notification_operations_router
from app.routers.system_health import router as system_health_router
from app.routers.support import router as support_router
from app.routers.documents import router as documents_router
from app.routers.merchant_applications import router as merchant_applications_router, admin_router as merchant_admin_router
from app.routers.merchant_pickups import merchant_router as merchant_pickups_router, operations_router as operations_pickups_router, partner_router as partner_pickups_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings.validate_for_startup()
    yield


app = FastAPI(title=settings.app_name, version="0.9.0", description="Backend API for the TimeDrop delivery scheduling pilot.", lifespan=lifespan)
app.add_middleware(
    TrustedHostMiddleware,
    allowed_hosts=settings.allowed_hosts,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)
app.include_router(auth_router)
app.include_router(parcels_router)
app.include_router(scheduling_router)
app.include_router(delivery_router)
app.include_router(notifications_router)
app.include_router(phone_verification_router)
app.include_router(operations_router)
app.include_router(analytics_router)
app.include_router(serviceability_router)
app.include_router(service_areas_router)
app.include_router(health_router)
app.include_router(notification_operations_router)
app.include_router(system_health_router)
app.include_router(support_router)
app.include_router(documents_router)
app.include_router(merchant_applications_router)
app.include_router(merchant_admin_router)
app.include_router(merchant_pickups_router)
app.include_router(operations_pickups_router)
app.include_router(partner_pickups_router)


@app.get("/", tags=["General"])
def root() -> dict[str, str]:
    return {"message": "Welcome to TimeDrop API", "docs": "/docs", "health": "/health"}


@app.get("/health", tags=["General"])
def health_check() -> dict[str, str]:
    return {"status": "ok", "service": "timedrop-api"}
