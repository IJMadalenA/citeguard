"""Django Ninja API instance wiring every feature router."""

from ninja import NinjaAPI

from citeguard.features.health.api import router as health_router
from citeguard.features.ingestion.api import router as documents_router
from citeguard.features.research.api import router as research_router

api = NinjaAPI()
api.add_router("/health", health_router)
api.add_router("/documents", documents_router)
api.add_router("/research", research_router)
